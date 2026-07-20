import sys
import os
from pathlib import Path

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QLineEdit, QComboBox, QListWidget, QListWidgetItem,
    QFileDialog, QMessageBox, QDialog, QRadioButton, QButtonGroup,
    QStatusBar, QToolBar, QSplitter, QTreeWidget, QTreeWidgetItem,
    QAbstractItemView, QStyledItemDelegate, QStyle, QSizePolicy,
    QDialogButtonBox, QFrame, QToolButton, QMenu, QProgressBar,
    QTextEdit, QScrollArea, QStackedWidget
)
from PySide6.QtCore import (
    Qt, QSize, QByteArray, QDataStream, QIODevice, QMimeData,
    Signal, QPoint, QRect, QThread
)
from PySide6.QtGui import (
    QAction, QIcon, QPixmap, QPainter, QFont, QColor, QBrush,
    QPen, QKeySequence, QShortcut, QFontMetrics, QPalette
)

from PIL.ImageQt import ImageQt

from organizer import (
    SmartFile, generar_thumbnail, TAM_THUMBNAIL, COLORES_CATEGORIA,
    EXT_IMAGENES, EXT_TEXTO, renderizar_pdf, extraer_texto
)


def ruta_recurso(rel):
    """Ruta a un recurso, tanto en desarrollo como empaquetado (PyInstaller)."""
    base = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel)


# Roles personalizados para QListWidgetItem
RUTA_ROLE = Qt.UserRole + 1
ASIGNADO_ROLE = Qt.UserRole + 2
CARPETA_ASIGNADA_ROLE = Qt.UserRole + 3
DUP_ROLE = Qt.UserRole + 4
DUP_CANT_ROLE = Qt.UserRole + 5


class DialogoCargando(QDialog):
    """Modal de feedback mientras se escanea y analiza la carpeta.

    Muestra una rueda de carga (barra indeterminada) durante el escaneo
    y una barra de progreso durante el análisis de duplicados. Opcional-
    mente permite cancelar el análisis.
    """

    cancelado = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Cargando")
        self.setModal(True)
        self.setFixedSize(400, 150)
        # Sin botón de cerrar en la barra de título: se cierra al terminar.
        self.setWindowFlags(Qt.Dialog | Qt.CustomizeWindowHint | Qt.WindowTitleHint)
        self.setStyleSheet("""
            QDialog { background-color: #2d2d2d; }
            QLabel { color: #e0e0e0; font-size: 14px; }
            QProgressBar {
                background-color: #1e1e1e; border: 1px solid #444;
                border-radius: 5px; height: 18px; text-align: center;
                color: #e0e0e0;
            }
            QProgressBar::chunk { background-color: #0078d4; border-radius: 4px; }
            QPushButton {
                background-color: #3a3a3a; color: #ccc; border: 1px solid #555;
                border-radius: 4px; padding: 6px 16px;
            }
            QPushButton:hover { background-color: #4a4a4a; }
        """)

        layout = QVBoxLayout(self)
        layout.setSpacing(14)
        layout.setContentsMargins(24, 22, 24, 20)

        self.label = QLabel("Escaneando archivos…")
        self.label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.label)

        self.barra = QProgressBar()
        self.barra.setRange(0, 0)  # indeterminado = rueda de carga
        self.barra.setTextVisible(False)
        layout.addWidget(self.barra)

        fila = QHBoxLayout()
        fila.addStretch()
        self.btn_cancelar = QPushButton("Cancelar")
        self.btn_cancelar.clicked.connect(self.cancelado.emit)
        fila.addWidget(self.btn_cancelar)
        fila.addStretch()
        layout.addLayout(fila)

    def modo_indeterminado(self, texto):
        self.label.setText(texto)
        self.barra.setRange(0, 0)
        self.barra.setTextVisible(False)
        self.btn_cancelar.setEnabled(False)

    def modo_progreso(self, texto):
        self.label.setText(texto)
        self.barra.setTextVisible(True)
        self.btn_cancelar.setEnabled(True)

    def actualizar(self, hechos, total):
        if total > 0:
            self.barra.setRange(0, total)
            self.barra.setValue(hechos)
            self.label.setText(f"Analizando duplicados…  {hechos}/{total}")
        else:
            self.barra.setRange(0, 1)
            self.barra.setValue(1)

    def closeEvent(self, event):
        # Impedir cierre manual mientras está activo; se cierra por código.
        event.ignore()


class TrabajadorDuplicados(QThread):
    """Ejecuta la detección de duplicados en segundo plano.

    Mantiene la interfaz responsiva mientras se leen y hashean los
    archivos. Emite progreso y un resumen al terminar.
    """

    progreso = Signal(int, int)      # (hechos, total)
    terminado = Signal(dict)         # resumen {grupos_dup, total_copias}

    def __init__(self, gestor, parent=None):
        super().__init__(parent)
        self.gestor = gestor
        self._cancelar = False

    def cancelar(self):
        self._cancelar = True

    def run(self):
        resumen = self.gestor.analizar_duplicados(
            callback_progreso=lambda h, t: self.progreso.emit(h, t),
            esta_cancelado=lambda: self._cancelar,
        )
        self.terminado.emit(resumen)


class DialogoDuplicados(QDialog):
    """Diálogo al mover fotos que incluyen duplicados."""

    def __init__(self, cantidad, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Archivos duplicados detectados")
        self.setMinimumWidth(480)
        self.setStyleSheet("""
            QDialog { background-color: #2d2d2d; color: #ccc; }
            QLabel { color: #ccc; font-size: 13px; }
            QRadioButton { color: #ccc; font-size: 13px; padding: 6px; }
            QRadioButton:hover { background-color: #3a3a3a; border-radius: 4px; }
        """)

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        msg = QLabel(
            f"Hay {cantidad} {'archivo duplicado' if cantidad == 1 else 'archivos duplicados'} "
            f"entre los seleccionados."
        )
        msg.setWordWrap(True)
        layout.addWidget(msg)

        layout.addWidget(QLabel("¿Qué quieres hacer?"))

        self.grupo = QButtonGroup(self)

        r1 = QRadioButton("Mover todos (originales y copias)")
        r1.setChecked(True)
        self.grupo.addButton(r1, 0)
        layout.addWidget(r1)

        r2 = QRadioButton("Mover solo las originales (ignorar copias)")
        self.grupo.addButton(r2, 1)
        layout.addWidget(r2)

        r3 = QRadioButton("Preguntar una por una")
        self.grupo.addButton(r3, 2)
        layout.addWidget(r3)

        layout.addSpacing(10)

        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        btns.setStyleSheet("""
            QPushButton { background-color: #0078d4; color: white;
                          border: none; padding: 6px 20px;
                          border-radius: 4px; font-weight: bold; }
            QPushButton:hover { background-color: #1a8ae8; }
        """)
        layout.addWidget(btns)

    def obtener_eleccion(self):
        return self.grupo.checkedId()


class DialogoOriginalMovido(QDialog):
    """Diálogo cuando el original de una copia ya fue movido."""

    def __init__(self, nombre_foto, carpeta_dest, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Original ya movido")
        self.setMinimumWidth(480)
        self.setStyleSheet("""
            QDialog { background-color: #2d2d2d; color: #ccc; }
            QLabel { color: #ccc; font-size: 13px; }
            QRadioButton { color: #ccc; font-size: 13px; padding: 6px; }
            QRadioButton:hover { background-color: #3a3a3a; border-radius: 4px; }
        """)

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        msg = QLabel(
            f'El archivo "{nombre_foto}" es idéntico a uno que '
            f'ya está en "{carpeta_dest}".'
        )
        msg.setWordWrap(True)
        layout.addWidget(msg)

        layout.addWidget(QLabel("¿Qué quieres hacer?"))

        self.grupo = QButtonGroup(self)

        r1 = QRadioButton(f'Moverla también a "{carpeta_dest}"')
        r1.setChecked(True)
        self.grupo.addButton(r1, 0)
        layout.addWidget(r1)

        r2 = QRadioButton("Moverla a la carpeta destino actual")
        self.grupo.addButton(r2, 1)
        layout.addWidget(r2)

        r3 = QRadioButton("No mover este archivo")
        self.grupo.addButton(r3, 2)
        layout.addWidget(r3)

        layout.addSpacing(10)

        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        btns.setStyleSheet("""
            QPushButton { background-color: #0078d4; color: white;
                          border: none; padding: 6px 20px;
                          border-radius: 4px; font-weight: bold; }
            QPushButton:hover { background-color: #1a8ae8; }
        """)
        layout.addWidget(btns)

    def obtener_eleccion(self):
        return self.grupo.checkedId()


class GrillaFotosWidget(QListWidget):
    """QListWidget personalizado para la grilla de fotos con drag."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setViewMode(QListWidget.IconMode)
        self.setIconSize(QSize(150, 150))
        self.setGridSize(QSize(170, 200))
        self.setResizeMode(QListWidget.Adjust)
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setDragEnabled(True)
        self.setDragDropMode(QAbstractItemView.DragOnly)
        self.setDefaultDropAction(Qt.MoveAction)
        self.setWrapping(True)
        self.setWordWrap(True)
        self.setSpacing(6)
        self.setFlow(QListWidget.LeftToRight)
        self.setStyleSheet("""
            QListWidget {
                background-color: #1a1a1a;
                border: none;
                outline: none;
            }
            QListWidget::item {
                background-color: #242424;
                border: 2px solid transparent;
                border-radius: 6px;
                padding: 4px;
            }
            QListWidget::item:selected {
                background-color: #264f78;
                border: 2px solid #0078d4;
            }
            QListWidget::item:hover {
                background-color: #2e2e2e;
                border: 2px solid #555;
            }
        """)

    def mimeData(self, items):
        mime = QMimeData()
        data = QByteArray()
        stream = QDataStream(data, QIODevice.WriteOnly)
        for item in items:
            ruta = item.data(RUTA_ROLE)
            if ruta:
                stream.writeQString(ruta)
        mime.setData('application/x-foto-ruta', data)
        return mime


class ListaCarpetasWidget(QListWidget):
    """QListWidget para carpetas destino que acepta drops."""

    carpeta_soltada = Signal(list, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setDragDropMode(QAbstractItemView.DropOnly)
        self.setDefaultDropAction(Qt.MoveAction)
        self.setStyleSheet("""
            QListWidget {
                background-color: #1a1a1a;
                border: 1px solid #333;
                border-radius: 4px;
            }
            QListWidget::item {
                padding: 10px 8px;
                border-radius: 4px;
                font-size: 13px;
            }
            QListWidget::item:selected {
                background-color: #264f78;
            }
            QListWidget::item:hover {
                background-color: #333;
            }
        """)

    def dragEnterEvent(self, event):
        if event.mimeData().hasFormat('application/x-foto-ruta'):
            event.acceptProposedAction()
        super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if event.mimeData().hasFormat('application/x-foto-ruta'):
            event.acceptProposedAction()
        super().dragMoveEvent(event)

    def dropEvent(self, event):
        mime = event.mimeData()
        if mime.hasFormat('application/x-foto-ruta'):
            data = mime.data('application/x-foto-ruta')
            stream = QDataStream(data, QIODevice.ReadOnly)
            rutas = []
            while not stream.atEnd():
                ruta = stream.readQString()
                rutas.append(ruta)

            item = self.itemAt(event.pos())
            if item and rutas:
                nombre_carpeta = item.data(Qt.UserRole)
                if nombre_carpeta:
                    self.carpeta_soltada.emit(rutas, nombre_carpeta)
                    event.acceptProposedAction()
                    return
        super().dropEvent(event)


class MenuTipos(QMenu):
    """Menú desplegable de tipos que NO se cierra al marcar/desmarcar
    una casilla, para permitir seleccionar varios tipos de una vez."""

    def mouseReleaseEvent(self, event):
        action = self.activeAction()
        if action and action.isCheckable() and action.isEnabled():
            action.trigger()  # alterna y emite triggered(checked)
            return  # se mantiene el menú abierto
        super().mouseReleaseEvent(event)


class PanelVistaPrevia(QWidget):
    """Panel lateral que previsualiza el archivo seleccionado.

    Se actualiza automáticamente al seleccionar un archivo:
      - Imágenes: se muestran a mayor tamaño.
      - PDF: se renderiza la página (con navegación ◀ n/N ▶).
      - Texto (.txt/.md/.csv/.log) y Word (.docx): se muestra el texto.
      - Otros: se muestran los metadatos del archivo.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pixmap_original = None
        self._ruta_pdf = None
        self._pagina_pdf = 0
        self._total_pdf = 0

        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 8, 4, 8)
        layout.setSpacing(6)

        layout.addWidget(QLabel("Vista previa:"))

        self.label_nombre = QLabel("—")
        self.label_nombre.setWordWrap(True)
        self.label_nombre.setStyleSheet("font-weight: bold; color: #e0e0e0;")
        layout.addWidget(self.label_nombre)

        self.label_meta = QLabel("")
        self.label_meta.setWordWrap(True)
        self.label_meta.setStyleSheet("color: #888; font-size: 11px;")
        layout.addWidget(self.label_meta)

        # Barra de navegación de páginas (solo visible en PDF).
        self.barra_pdf = QWidget()
        fila_pdf = QHBoxLayout(self.barra_pdf)
        fila_pdf.setContentsMargins(0, 0, 0, 0)
        fila_pdf.setSpacing(6)
        self.btn_pdf_prev = QPushButton("◀")
        self.btn_pdf_prev.setFixedWidth(36)
        self.btn_pdf_prev.clicked.connect(self._pdf_anterior)
        self.label_pdf_pag = QLabel("1/1")
        self.label_pdf_pag.setAlignment(Qt.AlignCenter)
        self.label_pdf_pag.setStyleSheet("color: #bbb; font-size: 12px;")
        self.btn_pdf_next = QPushButton("▶")
        self.btn_pdf_next.setFixedWidth(36)
        self.btn_pdf_next.clicked.connect(self._pdf_siguiente)
        fila_pdf.addWidget(self.btn_pdf_prev)
        fila_pdf.addWidget(self.label_pdf_pag, 1)
        fila_pdf.addWidget(self.btn_pdf_next)
        self.barra_pdf.hide()
        layout.addWidget(self.barra_pdf)

        # Contenido: pila con página de imagen (con scroll) y página de texto.
        self.stack = QStackedWidget()

        self.scroll_img = QScrollArea()
        self.scroll_img.setWidgetResizable(True)
        self.scroll_img.setAlignment(Qt.AlignCenter)
        self.scroll_img.setStyleSheet(
            "QScrollArea { background:#1a1a1a; border:1px solid #333;"
            " border-radius:4px; }")
        self.label_imagen = QLabel("Selecciona un archivo para previsualizar")
        self.label_imagen.setAlignment(Qt.AlignCenter)
        self.label_imagen.setWordWrap(True)
        self.label_imagen.setStyleSheet("color:#666; padding:20px;")
        self.scroll_img.setWidget(self.label_imagen)
        self.stack.addWidget(self.scroll_img)      # índice 0

        self.texto = QTextEdit()
        self.texto.setReadOnly(True)
        self.texto.setStyleSheet(
            "QTextEdit { background:#1a1a1a; color:#ccc; border:1px solid #333;"
            " border-radius:4px; font-family:Consolas,'Courier New',monospace;"
            " font-size:12px; padding:6px; }")
        self.stack.addWidget(self.texto)           # índice 1

        layout.addWidget(self.stack, 1)

    # ---- API pública ----

    def limpiar(self):
        self.label_nombre.setText("—")
        self.label_meta.setText("")
        self._reset_pdf()
        self._mensaje("Selecciona un archivo para previsualizar")

    def mostrar(self, foto):
        """Muestra la vista previa de un archivo (dict con metadatos)."""
        self._reset_pdf()
        self.label_nombre.setText(foto['nombre'])
        self.label_meta.setText(self._meta_texto(foto))

        ext = foto['ext']
        ruta = foto['ruta']
        if ext in EXT_IMAGENES:
            self._mostrar_imagen(ruta)
        elif ext == '.pdf':
            self._mostrar_pdf(ruta, 0)
        elif ext in EXT_TEXTO or ext == '.docx':
            self._mostrar_texto(ruta)
        else:
            self._mensaje(f"Sin vista previa disponible para {ext}")

    # ---- Helpers internos ----

    def _meta_texto(self, foto):
        import datetime
        tam = foto['tamano']
        if tam < 1024 * 1024:
            tam_txt = f"{tam / 1024:.0f} KB"
        else:
            tam_txt = f"{tam / (1024 * 1024):.1f} MB"
        fecha = datetime.datetime.fromtimestamp(
            foto['modificado']).strftime('%Y-%m-%d %H:%M')
        return f"{foto['categoria']} · {foto['ext']} · {tam_txt} · {fecha}"

    def _mensaje(self, texto):
        self._pixmap_original = None
        self.label_imagen.setPixmap(QPixmap())
        self.label_imagen.setText(texto)
        self.stack.setCurrentWidget(self.scroll_img)

    def _set_pixmap(self, pixmap):
        if pixmap.isNull():
            self._mensaje("No se pudo generar la vista previa")
            return
        self._pixmap_original = pixmap
        self.label_imagen.setText("")
        self.stack.setCurrentWidget(self.scroll_img)
        self._reescalar_pixmap()

    def _reescalar_pixmap(self):
        if self._pixmap_original is None:
            return
        ancho = max(60, self.scroll_img.viewport().width() - 6)
        ancho = min(ancho, self._pixmap_original.width())
        escalado = self._pixmap_original.scaledToWidth(
            ancho, Qt.SmoothTransformation)
        self.label_imagen.setPixmap(escalado)

    def _mostrar_imagen(self, ruta):
        try:
            img = Image.open(ruta).convert('RGB')
            img.thumbnail((1000, 1000), Image.Resampling.LANCZOS)
            self._set_pixmap(QPixmap.fromImage(ImageQt(img)))
        except Exception:
            self._mensaje("No se pudo abrir la imagen")

    def _mostrar_pdf(self, ruta, pagina):
        img, total = renderizar_pdf(ruta, pagina, ancho_max=1000)
        if img is None:
            self._mensaje("No se pudo renderizar el PDF")
            return
        self._ruta_pdf = ruta
        self._pagina_pdf = pagina
        self._total_pdf = total
        self._set_pixmap(QPixmap.fromImage(ImageQt(img)))
        self.label_pdf_pag.setText(f"{pagina + 1}/{total}")
        self.btn_pdf_prev.setEnabled(pagina > 0)
        self.btn_pdf_next.setEnabled(pagina < total - 1)
        self.barra_pdf.setVisible(total > 1)

    def _pdf_anterior(self):
        if self._ruta_pdf and self._pagina_pdf > 0:
            self._mostrar_pdf(self._ruta_pdf, self._pagina_pdf - 1)

    def _pdf_siguiente(self):
        if self._ruta_pdf and self._pagina_pdf < self._total_pdf - 1:
            self._mostrar_pdf(self._ruta_pdf, self._pagina_pdf + 1)

    def _mostrar_texto(self, ruta):
        txt = extraer_texto(ruta)
        if txt is None:
            self._mensaje("No se pudo leer el documento")
            return
        self.texto.setPlainText(txt if txt.strip() else "(documento vacío)")
        self.stack.setCurrentWidget(self.texto)

    def _reset_pdf(self):
        self._ruta_pdf = None
        self._pagina_pdf = 0
        self._total_pdf = 0
        self.barra_pdf.hide()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._reescalar_pixmap()


class VentanaPrincipal(QMainWindow):
    """Ventana principal de SmartFile."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("SmartFile")
        self.setMinimumSize(1200, 750)

        self.gestor = SmartFile()
        self.cache_thumbnails = {}
        self.rutas_asignadas = {}
        self.pagina_actual = 0
        self.tam_pagina_actual = 25
        self.busqueda_actual = ''
        self.orden_actual = 'nombre'
        self.filtro_actual = 'todos'
        self.total_filtradas = 0
        self.total_paginas = 0

        # Selección de tipos de archivo
        self.extensiones_seleccionadas = set()
        self.tipos_presentes = {}
        self.action_ext = {}
        self.action_cat = {}

        # Trabajador de detección de duplicados en segundo plano
        self.trabajador_dup = None
        self.dialogo_carga = None
        self._dup_cancelado = False

        self._setup_ui()
        self._setup_shortcuts()

    def _setup_ui(self):
        self._setup_styles()

        # Toolbar
        toolbar = QToolBar()
        toolbar.setStyleSheet("""
            QToolBar {
                background-color: #252525;
                border: none;
                border-bottom: 1px solid #333;
                padding: 4px 8px;
                spacing: 8px;
            }
        """)
        toolbar.setIconSize(QSize(20, 20))
        self.addToolBar(toolbar)

        self.btn_abrir = QAction("📂  Abrir Carpeta", self)
        self.btn_abrir.triggered.connect(self.abrir_carpeta)
        toolbar.addAction(self.btn_abrir)

        toolbar.addSeparator()

        self.btn_deshacer = QAction("↩  Deshacer", self)
        self.btn_deshacer.setEnabled(False)
        self.btn_deshacer.triggered.connect(self.deshacer_movimiento)
        toolbar.addAction(self.btn_deshacer)

        toolbar.addSeparator()

        # Selector de tipos de archivo a organizar
        self.menu_tipos = MenuTipos(self)
        self.menu_tipos.setStyleSheet("""
            QMenu {
                background-color: #2d2d2d; color: #ccc;
                border: 1px solid #444; padding: 4px;
            }
            QMenu::item { padding: 5px 22px 5px 8px; border-radius: 4px; }
            QMenu::item:selected { background-color: #333; }
            QMenu::indicator { width: 16px; height: 16px; }
            QMenu::separator { height: 1px; background: #444; margin: 4px 6px; }
        """)

        self.btn_tipos = QToolButton()
        self.btn_tipos.setText("🗂  Tipos ▾")
        self.btn_tipos.setEnabled(False)
        self.btn_tipos.setMenu(self.menu_tipos)
        self.btn_tipos.setPopupMode(QToolButton.InstantPopup)
        self.btn_tipos.setStyleSheet("""
            QToolButton {
                background-color: transparent; color: #ccc;
                border: none; padding: 6px 10px; font-size: 13px;
            }
            QToolButton:hover { background-color: #333; border-radius: 4px; }
            QToolButton:disabled { color: #666; }
            QToolButton::menu-indicator { image: none; }
        """)
        toolbar.addWidget(self.btn_tipos)

        toolbar.addSeparator()

        # Conmutador para mostrar/ocultar la columna de vista previa.
        self.btn_toggle_preview = QAction("👁  Vista previa", self)
        self.btn_toggle_preview.setCheckable(True)
        self.btn_toggle_preview.setChecked(True)
        self.btn_toggle_preview.setToolTip(
            "Mostrar u ocultar la columna de vista previa")
        self.btn_toggle_preview.triggered.connect(self._toggle_preview)
        toolbar.addAction(self.btn_toggle_preview)

        # Central widget
        central = QWidget()
        self.setCentralWidget(central)
        layout_main = QVBoxLayout(central)
        layout_main.setContentsMargins(0, 0, 0, 0)
        layout_main.setSpacing(0)

        # Splitter horizontal
        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(2)
        splitter.setStyleSheet("QSplitter::handle { background-color: #333; }")
        layout_main.addWidget(splitter)

        # ---- Panel izquierdo ----
        panel_izq = QWidget()
        layout_izq = QVBoxLayout(panel_izq)
        layout_izq.setContentsMargins(8, 8, 4, 8)
        layout_izq.setSpacing(6)
        splitter.addWidget(panel_izq)

        # Barra de controles superior
        barra_top = QHBoxLayout()
        barra_top.setSpacing(6)
        layout_izq.addLayout(barra_top)

        self.input_busqueda = QLineEdit()
        self.input_busqueda.setPlaceholderText("Buscar archivos por nombre...")
        self.input_busqueda.textChanged.connect(self._on_busqueda_cambiada)
        self.input_busqueda.setStyleSheet("padding: 5px 8px;")
        barra_top.addWidget(self.input_busqueda, 2)

        self.combo_orden = QComboBox()
        self.combo_orden.addItems(["Nombre", "Fecha", "Tamaño"])
        self.combo_orden.currentIndexChanged.connect(self._on_orden_cambiado)
        barra_top.addWidget(self.combo_orden)

        barra_top.addWidget(QLabel("Mostrar:"))
        self.combo_tam_pagina = QComboBox()
        self.combo_tam_pagina.addItems(["25", "30", "40", "50"])
        self.combo_tam_pagina.currentIndexChanged.connect(self._on_tam_pagina_cambiado)
        barra_top.addWidget(self.combo_tam_pagina)

        self.combo_filtro = QComboBox()
        self.combo_filtro.addItems(["Todos", "Solo duplicados", "Sin duplicados"])
        self.combo_filtro.currentIndexChanged.connect(self._on_filtro_cambiado)
        barra_top.addWidget(self.combo_filtro)

        # Grilla de fotos
        self.grilla_fotos = GrillaFotosWidget()
        self.grilla_fotos.itemSelectionChanged.connect(self._on_seleccion_cambiada)
        self.grilla_fotos.itemDoubleClicked.connect(self._on_foto_doble_click)
        layout_izq.addWidget(self.grilla_fotos)

        # Barra de paginación
        barra_pag = QHBoxLayout()
        barra_pag.setSpacing(8)
        layout_izq.addLayout(barra_pag)

        self.btn_anterior = QPushButton("◀  Anterior")
        self.btn_anterior.clicked.connect(self.ir_pagina_anterior)
        barra_pag.addWidget(self.btn_anterior)

        self.label_pagina = QLabel("Página 0 de 0")
        self.label_pagina.setAlignment(Qt.AlignCenter)
        self.label_pagina.setStyleSheet("font-size: 13px; color: #999;")
        barra_pag.addWidget(self.label_pagina, 1)

        self.btn_siguiente = QPushButton("Siguiente  ▶")
        self.btn_siguiente.clicked.connect(self.ir_pagina_siguiente)
        barra_pag.addWidget(self.btn_siguiente)

        # ---- Panel derecho ----
        panel_der = QWidget()
        layout_der = QVBoxLayout(panel_der)
        layout_der.setContentsMargins(4, 8, 8, 8)
        layout_der.setSpacing(6)
        splitter.addWidget(panel_der)

        # ---- Panel central: vista previa (se inserta entre grilla y carpetas) ----
        self.panel_preview = PanelVistaPrevia()
        splitter.insertWidget(1, self.panel_preview)

        splitter.setSizes([560, 360, 280])
        self.splitter = splitter
        self._sizes_preview = None

        # Crear carpeta
        layout_crear = QHBoxLayout()
        layout_crear.setSpacing(4)
        layout_der.addLayout(layout_crear)

        self.input_carpeta = QLineEdit()
        self.input_carpeta.setPlaceholderText("Nueva carpeta...")
        self.input_carpeta.returnPressed.connect(self.crear_carpeta)
        layout_crear.addWidget(self.input_carpeta)

        self.btn_crear_carpeta = QPushButton("+")
        self.btn_crear_carpeta.setFixedWidth(36)
        self.btn_crear_carpeta.clicked.connect(self.crear_carpeta)
        layout_crear.addWidget(self.btn_crear_carpeta)

        # Lista de carpetas
        layout_der.addWidget(QLabel("Carpetas destino:"))
        self.lista_carpetas = ListaCarpetasWidget()
        self.lista_carpetas.carpeta_soltada.connect(self._on_carpeta_soltada)
        self.lista_carpetas.itemClicked.connect(self._on_carpeta_clickeada)
        layout_der.addWidget(self.lista_carpetas, 1)

        # Separador
        linea = QFrame()
        linea.setFrameShape(QFrame.HLine)
        linea.setStyleSheet("background-color: #333; max-height: 1px;")
        layout_der.addWidget(linea)

        # Duplicados
        layout_der.addWidget(QLabel("Duplicados:"))
        self.arbol_dup = QTreeWidget()
        self.arbol_dup.setHeaderHidden(True)
        self.arbol_dup.setStyleSheet("""
            QTreeWidget {
                background-color: #1a1a1a;
                border: 1px solid #333;
                border-radius: 4px;
                color: #ccc;
                font-size: 12px;
            }
            QTreeWidget::item {
                padding: 4px;
            }
            QTreeWidget::item:hover {
                background-color: #333;
            }
        """)
        layout_der.addWidget(self.arbol_dup, 1)

        # Status bar
        self._setup_statusbar()

    def _setup_styles(self):
        self.setStyleSheet("""
            QMainWindow { background-color: #1e1e1e; }
            QWidget { color: #ccc; }
            QLabel { color: #ccc; }
            QPushButton {
                background-color: #0078d4; color: white;
                border: none; padding: 6px 14px;
                border-radius: 4px; font-weight: bold;
            }
            QPushButton:hover { background-color: #1a8ae8; }
            QPushButton:pressed { background-color: #005a9e; }
            QPushButton:disabled { background-color: #444; color: #777; }
            QLineEdit, QComboBox {
                background-color: #2d2d2d; color: #ccc;
                border: 1px solid #444; border-radius: 4px;
                padding: 4px 8px;
            }
            QComboBox::drop-down {
                border: none; width: 20px;
            }
            QComboBox::down-arrow {
                image: none;
                border-left: 4px solid transparent;
                border-right: 4px solid transparent;
                border-top: 6px solid #888;
                margin-right: 6px;
            }
            QComboBox QAbstractItemView {
                background-color: #2d2d2d; color: #ccc;
                selection-background-color: #264f78;
                border: 1px solid #444;
            }
        """)

    def _setup_statusbar(self):
        barra = QStatusBar()
        barra.setStyleSheet("""
            QStatusBar {
                background-color: #252525;
                color: #999;
                border-top: 1px solid #333;
                font-size: 12px;
            }
        """)
        self.setStatusBar(barra)

        self.label_estado = QLabel("Listo. Abre una carpeta para empezar.")
        barra.addWidget(self.label_estado)

        self.label_conteo = QLabel("")
        barra.addPermanentWidget(self.label_conteo)

        self.label_dup = QLabel("")
        barra.addPermanentWidget(self.label_dup)

        self.label_deshacer = QLabel("")
        barra.addPermanentWidget(self.label_deshacer)

    def _setup_shortcuts(self):
        QShortcut(QKeySequence("Ctrl+Z"), self, self.deshacer_movimiento)
        QShortcut(QKeySequence("Ctrl+O"), self, self.abrir_carpeta)
        for i in range(1, 10):
            QShortcut(QKeySequence(str(i)), self,
                      lambda idx=i: self.asignar_a_carpeta_por_indice(idx - 1))

    # ---- Acciones principales ----

    def abrir_carpeta(self):
        carpeta = QFileDialog.getExistingDirectory(
            self, "Seleccionar carpeta a organizar")
        if not carpeta:
            return

        # Si había un análisis previo en curso, se cancela antes de recargar.
        self._detener_trabajador_dup()

        # Modal de feedback: rueda de carga mientras se escanea.
        self.dialogo_carga = DialogoCargando(self)
        self.dialogo_carga.modo_indeterminado("Escaneando archivos…")
        self.dialogo_carga.show()
        self.label_estado.setText("Escaneando archivos...")
        QApplication.processEvents()

        # Escaneo rápido (no lee el contenido de los archivos).
        resumen = self.gestor.cargar_carpeta(carpeta)

        self.cache_thumbnails.clear()
        self.rutas_asignadas.clear()
        self.pagina_actual = 0

        # Por defecto se organizan todos los tipos conocidos (excepto 'Otros')
        self.tipos_presentes = self.gestor.extensiones_presentes()
        seleccion = set()
        for cat, exts in self.tipos_presentes.items():
            if cat != 'Otros':
                seleccion.update(exts)
        if not seleccion:  # carpeta solo con archivos "Otros"
            seleccion = {e for exts in self.tipos_presentes.values() for e in exts}
        self.extensiones_seleccionadas = seleccion
        self._construir_menu_tipos()
        self.btn_tipos.setEnabled(bool(self.tipos_presentes))

        # La grilla ya se puede mostrar de inmediato; los duplicados llegan
        # después, desde el hilo en segundo plano.
        self._refrescar_grilla()
        self._refrescar_carpetas()
        self._refrescar_duplicados()
        self.panel_preview.limpiar()

        self.label_estado.setText(
            f"✅ {resumen['total']} archivos cargados desde:\n{carpeta}")
        self.label_conteo.setText(f"{resumen['total']} archivos")
        self.label_dup.setText(" | Analizando duplicados…")
        self.label_deshacer.setText("")
        self.btn_deshacer.setEnabled(False)

        # El modal pasa a mostrar el progreso del análisis de duplicados.
        self._dup_cancelado = False
        self.dialogo_carga.modo_progreso("Analizando duplicados…")

        # Lanzar detección de duplicados en segundo plano.
        self.trabajador_dup = TrabajadorDuplicados(self.gestor, self)
        self.trabajador_dup.progreso.connect(self._on_progreso_duplicados)
        self.trabajador_dup.terminado.connect(self._on_duplicados_listos)
        self.dialogo_carga.cancelado.connect(self.trabajador_dup.cancelar)
        self.dialogo_carga.cancelado.connect(self._on_cancelar_duplicados)
        self.trabajador_dup.start()

    def _toggle_preview(self, visible):
        """Muestra u oculta la columna de vista previa."""
        if visible:
            self.panel_preview.show()
            if self._sizes_preview:
                self.splitter.setSizes(self._sizes_preview)
        else:
            # Recordar el reparto actual para restaurarlo al reabrir.
            self._sizes_preview = self.splitter.sizes()
            self.panel_preview.hide()

    def _on_cancelar_duplicados(self):
        self._dup_cancelado = True
        dlg = getattr(self, 'dialogo_carga', None)
        if dlg is not None:
            dlg.modo_indeterminado("Cancelando…")

    def _detener_trabajador_dup(self):
        """Cancela y espera al trabajador de duplicados si está activo."""
        if self.trabajador_dup is not None:
            # Desconectar para que un 'terminado' en cola no afecte a la
            # nueva carga (el usuario reabrió mientras analizaba).
            try:
                self.trabajador_dup.terminado.disconnect()
                self.trabajador_dup.progreso.disconnect()
            except (RuntimeError, TypeError):
                pass
            if self.trabajador_dup.isRunning():
                self.trabajador_dup.cancelar()
                self.trabajador_dup.wait()
        self.trabajador_dup = None

        # Cerrar cualquier modal de carga que siguiera abierto.
        dlg = getattr(self, 'dialogo_carga', None)
        if dlg is not None:
            dlg.accept()
            self.dialogo_carga = None

    def _on_progreso_duplicados(self, hechos, total):
        dlg = getattr(self, 'dialogo_carga', None)
        if dlg is not None:
            dlg.actualizar(hechos, total)
        if total > 0:
            self.label_dup.setText(
                f" | Analizando duplicados… {hechos}/{total}")

    def _on_duplicados_listos(self, resumen):
        # El trabajador terminó: cerrar modal y refrescar vista.
        dlg = getattr(self, 'dialogo_carga', None)
        if dlg is not None:
            dlg.accept()  # cierra el modal (closeEvent solo bloquea el botón X)
            self.dialogo_carga = None

        self._refrescar_grilla()
        self._refrescar_duplicados()
        if self._dup_cancelado:
            self.label_dup.setText(" | Análisis de duplicados cancelado")
        else:
            self.label_dup.setText(
                f" | {resumen['grupos_dup']} grupos duplicados "
                f"({resumen['total_copias']} copias)")

    # ---- Selector de tipos de archivo ----

    def _construir_menu_tipos(self):
        """Rellena el menú 'Tipos' con las categorías y extensiones
        presentes en la carpeta cargada."""
        self.menu_tipos.clear()
        self.action_ext = {}
        self.action_cat = {}

        for cat, exts in self.tipos_presentes.items():
            act_cat = QAction(cat, self.menu_tipos)
            act_cat.setCheckable(True)
            fuente = act_cat.font()
            fuente.setBold(True)
            act_cat.setFont(fuente)
            act_cat.triggered.connect(
                lambda checked, c=cat: self._toggle_categoria(c, checked))
            self.menu_tipos.addAction(act_cat)
            self.action_cat[cat] = act_cat

            for e in exts:
                act = QAction(f"        {e}", self.menu_tipos)
                act.setCheckable(True)
                act.triggered.connect(
                    lambda checked, ex=e: self._toggle_ext(ex, checked))
                self.menu_tipos.addAction(act)
                self.action_ext[e] = act

            self.menu_tipos.addSeparator()

        act_todo = QAction("Seleccionar todo", self.menu_tipos)
        act_todo.triggered.connect(lambda: self._seleccionar_todos_tipos(True))
        self.menu_tipos.addAction(act_todo)

        act_nada = QAction("Quitar todo", self.menu_tipos)
        act_nada.triggered.connect(lambda: self._seleccionar_todos_tipos(False))
        self.menu_tipos.addAction(act_nada)

        self._sincronizar_menu_tipos()

    def _toggle_ext(self, ext, checked):
        if checked:
            self.extensiones_seleccionadas.add(ext)
        else:
            self.extensiones_seleccionadas.discard(ext)
        self._sincronizar_categorias()
        self._actualizar_boton_tipos()
        self.pagina_actual = 0
        self._refrescar_grilla()

    def _toggle_categoria(self, cat, checked):
        for e in self.tipos_presentes.get(cat, []):
            if checked:
                self.extensiones_seleccionadas.add(e)
            else:
                self.extensiones_seleccionadas.discard(e)
            if e in self.action_ext:
                self.action_ext[e].setChecked(checked)
        self._actualizar_boton_tipos()
        self.pagina_actual = 0
        self._refrescar_grilla()

    def _seleccionar_todos_tipos(self, marcar):
        if marcar:
            self.extensiones_seleccionadas = set(self.action_ext.keys())
        else:
            self.extensiones_seleccionadas = set()
        self._sincronizar_menu_tipos()
        self.pagina_actual = 0
        self._refrescar_grilla()

    def _sincronizar_categorias(self):
        """Marca cada categoría solo si todas sus extensiones están activas."""
        for cat, exts in self.tipos_presentes.items():
            todas = bool(exts) and all(
                e in self.extensiones_seleccionadas for e in exts)
            if cat in self.action_cat:
                self.action_cat[cat].setChecked(todas)

    def _sincronizar_menu_tipos(self):
        """Sincroniza el estado visual de las casillas con la selección."""
        for e, act in self.action_ext.items():
            act.setChecked(e in self.extensiones_seleccionadas)
        self._sincronizar_categorias()
        self._actualizar_boton_tipos()

    def _actualizar_boton_tipos(self):
        n = len(self.extensiones_seleccionadas)
        total = len(self.action_ext)
        self.btn_tipos.setText(f"🗂  Tipos ({n}/{total}) ▾")

    def deshacer_movimiento(self):
        deshechos = self.gestor.deshacer()
        if deshechos is None:
            return

        for dst, src in deshechos:
            if src in self.rutas_asignadas:
                del self.rutas_asignadas[src]

        self.label_estado.setText(f"↩ Deshecho: {len(deshechos)} fotos devueltas")

        n = len(self.gestor.log_movimientos)
        self.btn_deshacer.setEnabled(n > 0)
        self.label_deshacer.setText(
            f"↩ Deshacer ({n}/{self.gestor.MAX_DESHACER})" if n > 0 else ""
        )

        self._refrescar_grilla()
        self._refrescar_carpetas()
        self._refrescar_duplicados()

    # ---- Navegación de páginas ----

    def ir_pagina_anterior(self):
        if self.pagina_actual > 0:
            self.pagina_actual -= 1
            self._refrescar_grilla()

    def ir_pagina_siguiente(self):
        if self.pagina_actual < self.total_paginas - 1:
            self.pagina_actual += 1
            self._refrescar_grilla()

    # ---- Handlers de controles ----

    def _on_busqueda_cambiada(self, texto):
        self.busqueda_actual = texto
        self.pagina_actual = 0
        self._refrescar_grilla()

    def _on_orden_cambiado(self, idx):
        mapa = {0: 'nombre', 1: 'fecha', 2: 'tamano'}
        self.orden_actual = mapa.get(idx, 'nombre')
        self.pagina_actual = 0
        self._refrescar_grilla()

    def _on_tam_pagina_cambiado(self, idx):
        self.tam_pagina_actual = int(self.combo_tam_pagina.currentText())
        self.pagina_actual = 0
        self._refrescar_grilla()

    def _on_filtro_cambiado(self, idx):
        mapa = {0: 'todos', 1: 'duplicados', 2: 'sin_duplicados'}
        self.filtro_actual = mapa.get(idx, 'todos')
        self.pagina_actual = 0
        self._refrescar_grilla()

    def _on_seleccion_cambiada(self):
        items = self.grilla_fotos.selectedItems()
        if not items:
            self.panel_preview.limpiar()
            return
        if len(items) == 1:
            ruta = items[0].data(RUTA_ROLE)
            if ruta:
                # Mostrar la ruta de origen completa del archivo seleccionado.
                self.label_estado.setText(f"📄 {ruta}")
                self.label_estado.setToolTip(ruta)
                foto = next(
                    (f for f in self.gestor.todas_las_fotos
                     if f['ruta'] == ruta), None)
                if foto is not None:
                    self.panel_preview.mostrar(foto)
        else:
            self.label_estado.setText(f"{len(items)} archivos seleccionados")
            self.label_estado.setToolTip("")

    def _on_foto_doble_click(self, item):
        ruta = item.data(RUTA_ROLE)
        if not ruta:
            return
        try:
            os.startfile(ruta)  # abre con la app predeterminada de Windows
        except Exception:
            QMessageBox.warning(self, "Error",
                                "No se pudo abrir el archivo.")

    def _on_carpeta_clickeada(self, item):
        nombre_carpeta = item.data(Qt.UserRole)
        if not nombre_carpeta:
            return
        items_seleccionados = self.grilla_fotos.selectedItems()
        if not items_seleccionados:
            QMessageBox.information(self, "Info",
                                    "Selecciona archivos primero en el panel izquierdo.")
            return
        self._mover_seleccionadas_a_carpeta(nombre_carpeta, items_seleccionados)

    def _on_carpeta_soltada(self, rutas, nombre_carpeta):
        items = []
        for i in range(self.grilla_fotos.count()):
            item = self.grilla_fotos.item(i)
            if item.data(RUTA_ROLE) in rutas:
                items.append(item)
        if items:
            self._mover_seleccionadas_a_carpeta(nombre_carpeta, items)

    def asignar_a_carpeta_por_indice(self, idx):
        if idx < self.lista_carpetas.count():
            item = self.lista_carpetas.item(idx)
            if item:
                nombre = item.data(Qt.UserRole)
                if nombre:
                    seleccionados = self.grilla_fotos.selectedItems()
                    if seleccionados:
                        self._mover_seleccionadas_a_carpeta(nombre, seleccionados)

    # ---- Lógica de movimiento ----

    def _mover_seleccionadas_a_carpeta(self, nombre_carpeta, items):
        # Filtrar ya asignados
        items = [
            it for it in items
            if it.data(RUTA_ROLE) not in self.rutas_asignadas
        ]
        if not items:
            QMessageBox.information(self, "Info",
                                    "Todos los archivos seleccionados ya fueron asignados.")
            return

        rutas = [it.data(RUTA_ROLE) for it in items]

        # Verificar duplicados entre seleccionados
        rutas_copia = [r for r in rutas if self.gestor.es_copia_duplicado(r)]

        if rutas_copia:
            dialogo = DialogoDuplicados(len(rutas_copia), self)
            if dialogo.exec() != QDialog.Accepted:
                return

            eleccion = dialogo.obtener_eleccion()
            if eleccion == 1:  # Solo originales
                rutas = [r for r in rutas if r not in rutas_copia]
            elif eleccion == 2:  # Preguntar una por una
                rutas_final = []
                for r in rutas:
                    if r in rutas_copia:
                        grupo = self.gestor.obtener_grupo_duplicado(r)
                        if grupo and grupo['original']['ruta'] in self.rutas_asignadas:
                            carpeta_orig = self.rutas_asignadas[
                                grupo['original']['ruta']]
                            dlg = DialogoOriginalMovido(
                                os.path.basename(r), carpeta_orig, self)
                            if dlg.exec() != QDialog.Accepted:
                                continue
                            c = dlg.obtener_eleccion()
                            if c == 2:
                                continue
                        rutas_final.append(r)
                    else:
                        rutas_final.append(r)
                rutas = rutas_final

        if not rutas:
            return

        movidos = self.gestor.mover_fotos_a_carpeta(rutas, nombre_carpeta)
        if not movidos:
            return

        for src, dst in movidos:
            self.rutas_asignadas[src] = nombre_carpeta

        self.label_estado.setText(
            f"✅ Movidos {len(movidos)} archivos a \"{nombre_carpeta}\"")

        n = len(self.gestor.log_movimientos)
        self.btn_deshacer.setEnabled(n > 0)
        self.label_deshacer.setText(
            f"↩ Deshacer ({n}/{self.gestor.MAX_DESHACER})")

        self._refrescar_grilla()
        self._refrescar_carpetas()
        self._refrescar_duplicados()

    def crear_carpeta(self):
        nombre = self.input_carpeta.text().strip()
        if not nombre:
            return
        try:
            self.gestor.crear_carpeta(nombre)
            self.input_carpeta.clear()
            self._refrescar_carpetas()
            self.label_estado.setText(f"📁 Carpeta \"{nombre}\" creada")
        except Exception as e:
            QMessageBox.warning(self, "Error",
                                f"No se pudo crear la carpeta:\n{e}")

    # ---- Refrescos de UI ----

    def _refrescar_grilla(self):
        self.grilla_fotos.clear()

        fotos, total_pag, total_filt = self.gestor.obtener_pagina_fotos(
            pagina=self.pagina_actual,
            tam_pagina=self.tam_pagina_actual,
            busqueda=self.busqueda_actual,
            orden=self.orden_actual,
            filtro=self.filtro_actual,
            extensiones=self.extensiones_seleccionadas,
        )

        self.total_paginas = total_pag
        self.total_filtradas = total_filt

        # Mapa rápido: ruta -> cantidad de copias en grupo
        dup_lookup = {}
        for g in self.gestor.grupos_duplicados:
            for p in g['copias']:
                dup_lookup[p['ruta']] = len(g['fotos'])

        for foto in fotos:
            ruta = foto['ruta']
            nombre = foto['nombre']

            item = QListWidgetItem()
            item.setText(nombre)
            item.setData(RUTA_ROLE, ruta)
            item.setData(DUP_ROLE, ruta in dup_lookup)
            item.setData(DUP_CANT_ROLE, dup_lookup.get(ruta, 0))

            pixmap = self._obtener_thumbnail(foto)

            if ruta in self.rutas_asignadas:
                carpeta = self.rutas_asignadas[ruta]
                pixmap = self._hacer_thumbnail_asignado(pixmap, carpeta)
                item.setFlags(item.flags() & ~Qt.ItemIsSelectable)

            item.setIcon(QIcon(pixmap))
            self.grilla_fotos.addItem(item)

        if self.total_filtradas > 0:
            self.label_pagina.setText(
                f"Página {self.pagina_actual + 1} de {self.total_paginas}  "
                f"({self.total_filtradas} archivos)")
        else:
            self.label_pagina.setText("Sin resultados")

        self.btn_anterior.setEnabled(self.pagina_actual > 0)
        self.btn_siguiente.setEnabled(
            self.pagina_actual < self.total_paginas - 1)

    def _obtener_thumbnail(self, foto):
        ruta = foto['ruta']
        if ruta in self.cache_thumbnails:
            return self.cache_thumbnails[ruta]

        if foto['categoria'] == 'Imágenes':
            try:
                pil_img = generar_thumbnail(ruta)
                if pil_img:
                    qt_img = ImageQt(pil_img)
                    pixmap = QPixmap.fromImage(qt_img)
                else:
                    pixmap = self._thumbnail_generico(foto)
            except Exception:
                pixmap = self._thumbnail_generico(foto)
        else:
            pixmap = self._thumbnail_generico(foto)

        self.cache_thumbnails[ruta] = pixmap
        return pixmap

    def _thumbnail_generico(self, foto):
        """Dibuja un ícono de archivo con la extensión, coloreado por categoría."""
        ext = foto['ext'].lstrip('.').upper()
        r, g, b = COLORES_CATEGORIA.get(foto['categoria'], (120, 120, 120))

        pixmap = QPixmap(150, 150)
        pixmap.fill(QColor(36, 36, 36))

        p = QPainter(pixmap)
        p.setRenderHint(QPainter.Antialiasing)

        # Hoja de documento con esquina doblada
        cuerpo = QRect(38, 26, 74, 98)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(r, g, b))
        p.drawRoundedRect(cuerpo, 8, 8)

        p.setBrush(QColor(255, 255, 255, 60))
        p.drawRect(QRect(cuerpo.right() - 22, cuerpo.top(), 22, 22))

        # Etiqueta con la extensión
        p.setPen(QColor(255, 255, 255))
        fuente = QFont("Segoe UI", 13, QFont.Bold)
        p.setFont(fuente)
        p.drawText(cuerpo, Qt.AlignCenter, ext[:5])

        p.end()
        return pixmap

    def _hacer_thumbnail_asignado(self, pixmap, nombre_carpeta):
        size = pixmap.size()
        resultado = QPixmap(size)
        resultado.fill(Qt.transparent)

        p = QPainter(resultado)
        p.begin(resultado)

        # Versión semi-transparente
        p.setOpacity(0.35)
        p.drawPixmap(0, 0, pixmap)

        # Barra inferior oscura
        p.setOpacity(0.7)
        p.fillRect(QRect(0, size.height() - 28, size.width(), 28),
                   QColor(0, 0, 0, 200))

        # Texto del nombre de carpeta
        p.setOpacity(1.0)
        p.setPen(QColor(76, 175, 80))
        fuente = QFont("Segoe UI", 9, QFont.Bold)
        p.setFont(fuente)
        p.drawText(QRect(2, size.height() - 26, size.width() - 4, 24),
                   Qt.AlignCenter, nombre_carpeta)

        p.end()
        return resultado

    def _refrescar_carpetas(self):
        self.lista_carpetas.clear()
        carpetas = self.gestor.obtener_carpetas_destino()
        for c in carpetas:
            texto = f"📁  {c['nombre']}  ({c['conteo']})"
            item = QListWidgetItem(texto)
            item.setData(Qt.UserRole, c['nombre'])
            self.lista_carpetas.addItem(item)

    def _refrescar_duplicados(self):
        self.arbol_dup.clear()
        if not self.gestor.grupos_duplicados:
            item = QTreeWidgetItem(["No hay duplicados"])
            item.setForeground(0, QColor(100, 100, 100))
            self.arbol_dup.addTopLevelItem(item)
            return

        for i, grupo in enumerate(self.gestor.grupos_duplicados):
            nombre_original = grupo['original']['nombre']
            cantidad = len(grupo['fotos'])
            padre = QTreeWidgetItem([
                f"  Grupo {i + 1}: {nombre_original}  (×{cantidad})"
            ])
            padre.setForeground(0, QColor(255, 152, 0))
            fuente = padre.font(0)
            fuente.setBold(True)
            padre.setFont(0, fuente)

            for p in grupo['fotos']:
                if p['ruta'] in self.rutas_asignadas:
                    estado = "✓"
                    color = QColor(76, 175, 80)
                elif p is grupo['original']:
                    estado = "★"
                    color = QColor(100, 180, 255)
                else:
                    estado = "○"
                    color = QColor(200, 200, 200)

                hijo = QTreeWidgetItem([f"  {estado}  {p['nombre']}"])
                hijo.setForeground(0, color)
                hijo.setData(0, Qt.UserRole, p['ruta'])
                padre.addChild(hijo)

            self.arbol_dup.addTopLevelItem(padre)
            padre.setExpanded(False)

    def closeEvent(self, event):
        # Detener el análisis en segundo plano antes de cerrar, para no
        # destruir un QThread en ejecución.
        self._detener_trabajador_dup()
        super().closeEvent(event)


def main():
    app = QApplication(sys.argv)
    app.setStyle('Fusion')

    # Ícono de la aplicación (ventana y barra de tareas).
    icono = ruta_recurso('icono.ico')
    if os.path.exists(icono):
        app.setWindowIcon(QIcon(icono))

    paleta = app.palette()
    paleta.setColor(QPalette.Window, QColor(30, 30, 30))
    paleta.setColor(QPalette.WindowText, QColor(204, 204, 204))
    paleta.setColor(QPalette.Base, QColor(26, 26, 26))
    paleta.setColor(QPalette.AlternateBase, QColor(42, 42, 42))
    paleta.setColor(QPalette.ToolTipBase, QColor(50, 50, 50))
    paleta.setColor(QPalette.ToolTipText, QColor(204, 204, 204))
    paleta.setColor(QPalette.Text, QColor(204, 204, 204))
    paleta.setColor(QPalette.Button, QColor(45, 45, 45))
    paleta.setColor(QPalette.ButtonText, QColor(204, 204, 204))
    paleta.setColor(QPalette.BrightText, QColor(255, 50, 50))
    paleta.setColor(QPalette.Link, QColor(0, 120, 212))
    paleta.setColor(QPalette.Highlight, QColor(0, 120, 212))
    paleta.setColor(QPalette.HighlightedText, QColor(255, 255, 255))
    app.setPalette(paleta)

    ventana = VentanaPrincipal()
    ventana.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
