import sys
import os
from pathlib import Path

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QLineEdit, QComboBox, QListWidget, QListWidgetItem,
    QFileDialog, QMessageBox, QDialog, QRadioButton, QButtonGroup,
    QStatusBar, QToolBar, QSplitter, QTreeWidget, QTreeWidgetItem,
    QAbstractItemView, QStyledItemDelegate, QStyle, QSizePolicy,
    QDialogButtonBox, QFrame
)
from PySide6.QtCore import (
    Qt, QSize, QByteArray, QDataStream, QIODevice, QMimeData,
    Signal, QPoint, QRect
)
from PySide6.QtGui import (
    QAction, QIcon, QPixmap, QPainter, QFont, QColor, QBrush,
    QPen, QKeySequence, QShortcut, QFontMetrics, QPalette
)

from PIL import Image
from PIL.ImageQt import ImageQt

from organizer import Organizador, generar_thumbnail, TAM_THUMBNAIL


# Roles personalizados para QListWidgetItem
RUTA_ROLE = Qt.UserRole + 1
ASIGNADO_ROLE = Qt.UserRole + 2
CARPETA_ASIGNADA_ROLE = Qt.UserRole + 3
DUP_ROLE = Qt.UserRole + 4
DUP_CANT_ROLE = Qt.UserRole + 5


class DialogoDuplicados(QDialog):
    """Diálogo al mover fotos que incluyen duplicados."""

    def __init__(self, cantidad, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Fotos duplicadas detectadas")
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
            f"Hay {cantidad} {'foto duplicada' if cantidad == 1 else 'fotos duplicadas'} "
            f"entre las seleccionadas."
        )
        msg.setWordWrap(True)
        layout.addWidget(msg)

        layout.addWidget(QLabel("¿Qué quieres hacer?"))

        self.grupo = QButtonGroup(self)

        r1 = QRadioButton("Mover todas (originales y copias)")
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
            f'La foto "{nombre_foto}" es idéntica a una que '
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

        r3 = QRadioButton("No mover esta foto")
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


class VentanaPrincipal(QMainWindow):
    """Ventana principal del Organizador de Fotos."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Organizador de Fotos")
        self.setMinimumSize(1200, 750)

        self.organizador = Organizador()
        self.cache_thumbnails = {}
        self.rutas_asignadas = {}
        self.pagina_actual = 0
        self.tam_pagina_actual = 25
        self.busqueda_actual = ''
        self.orden_actual = 'nombre'
        self.filtro_actual = 'todos'
        self.total_filtradas = 0
        self.total_paginas = 0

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
        self.input_busqueda.setPlaceholderText("Buscar fotos por nombre...")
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

        splitter.setSizes([850, 300])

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
            self, "Seleccionar carpeta con fotos")
        if not carpeta:
            return

        self.label_estado.setText("Escaneando y analizando fotos...")
        QApplication.processEvents()

        resumen = self.organizador.cargar_carpeta(carpeta)

        self.cache_thumbnails.clear()
        self.rutas_asignadas.clear()
        self.pagina_actual = 0

        self._refrescar_grilla()
        self._refrescar_carpetas()
        self._refrescar_duplicados()

        texto_dup = (
            f" | {resumen['grupos_dup']} grupos duplicados "
            f"({resumen['total_copias']} copias)"
        )
        self.label_estado.setText(
            f"✅ {resumen['total']} fotos cargadas desde:\n{carpeta}")
        self.label_conteo.setText(f"{resumen['total']} fotos")
        self.label_dup.setText(texto_dup)
        self.label_deshacer.setText("")
        self.btn_deshacer.setEnabled(False)

    def deshacer_movimiento(self):
        deshechos = self.organizador.deshacer()
        if deshechos is None:
            return

        for dst, src in deshechos:
            if src in self.rutas_asignadas:
                del self.rutas_asignadas[src]

        self.label_estado.setText(f"↩ Deshecho: {len(deshechos)} fotos devueltas")

        n = len(self.organizador.log_movimientos)
        self.btn_deshacer.setEnabled(n > 0)
        self.label_deshacer.setText(
            f"↩ Deshacer ({n}/{self.organizador.MAX_DESHACER})" if n > 0 else ""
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
        pass

    def _on_foto_doble_click(self, item):
        ruta = item.data(RUTA_ROLE)
        if ruta:
            try:
                img = Image.open(ruta)
                img.show()
            except Exception:
                QMessageBox.warning(self, "Error",
                                    "No se pudo abrir la imagen.")

    def _on_carpeta_clickeada(self, item):
        nombre_carpeta = item.data(Qt.UserRole)
        if not nombre_carpeta:
            return
        items_seleccionados = self.grilla_fotos.selectedItems()
        if not items_seleccionados:
            QMessageBox.information(self, "Info",
                                    "Selecciona fotos primero en el panel izquierdo.")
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
                                    "Todas las fotos seleccionadas ya fueron asignadas.")
            return

        rutas = [it.data(RUTA_ROLE) for it in items]

        # Verificar duplicados entre seleccionados
        rutas_copia = [r for r in rutas if self.organizador.es_copia_duplicado(r)]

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
                        grupo = self.organizador.obtener_grupo_duplicado(r)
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

        movidos = self.organizador.mover_fotos_a_carpeta(rutas, nombre_carpeta)
        if not movidos:
            return

        for src, dst in movidos:
            self.rutas_asignadas[src] = nombre_carpeta

        self.label_estado.setText(
            f"✅ Movidas {len(movidos)} fotos a \"{nombre_carpeta}\"")

        n = len(self.organizador.log_movimientos)
        self.btn_deshacer.setEnabled(n > 0)
        self.label_deshacer.setText(
            f"↩ Deshacer ({n}/{self.organizador.MAX_DESHACER})")

        self._refrescar_grilla()
        self._refrescar_carpetas()
        self._refrescar_duplicados()

    def crear_carpeta(self):
        nombre = self.input_carpeta.text().strip()
        if not nombre:
            return
        try:
            self.organizador.crear_carpeta(nombre)
            self.input_carpeta.clear()
            self._refrescar_carpetas()
            self.label_estado.setText(f"📁 Carpeta \"{nombre}\" creada")
        except Exception as e:
            QMessageBox.warning(self, "Error",
                                f"No se pudo crear la carpeta:\n{e}")

    # ---- Refrescos de UI ----

    def _refrescar_grilla(self):
        self.grilla_fotos.clear()

        fotos, total_pag, total_filt = self.organizador.obtener_pagina_fotos(
            pagina=self.pagina_actual,
            tam_pagina=self.tam_pagina_actual,
            busqueda=self.busqueda_actual,
            orden=self.orden_actual,
            filtro=self.filtro_actual,
        )

        self.total_paginas = total_pag
        self.total_filtradas = total_filt

        # Mapa rápido: ruta -> cantidad de copias en grupo
        dup_lookup = {}
        for g in self.organizador.grupos_duplicados:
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

            pixmap = self._obtener_thumbnail(ruta)

            if ruta in self.rutas_asignadas:
                carpeta = self.rutas_asignadas[ruta]
                pixmap = self._hacer_thumbnail_asignado(pixmap, carpeta)
                item.setFlags(item.flags() & ~Qt.ItemIsSelectable)

            item.setIcon(QIcon(pixmap))
            self.grilla_fotos.addItem(item)

        if self.total_filtradas > 0:
            self.label_pagina.setText(
                f"Página {self.pagina_actual + 1} de {self.total_paginas}  "
                f"({self.total_filtradas} fotos)")
        else:
            self.label_pagina.setText("Sin resultados")

        self.btn_anterior.setEnabled(self.pagina_actual > 0)
        self.btn_siguiente.setEnabled(
            self.pagina_actual < self.total_paginas - 1)

    def _obtener_thumbnail(self, ruta):
        if ruta in self.cache_thumbnails:
            return self.cache_thumbnails[ruta]

        try:
            pil_img = generar_thumbnail(ruta)
            if pil_img:
                qt_img = ImageQt(pil_img)
                pixmap = QPixmap.fromImage(qt_img)
            else:
                pixmap = QPixmap(150, 150)
                pixmap.fill(QColor(50, 50, 50))
        except Exception:
            pixmap = QPixmap(150, 150)
            pixmap.fill(QColor(50, 50, 50))

        self.cache_thumbnails[ruta] = pixmap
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
        carpetas = self.organizador.obtener_carpetas_destino()
        for c in carpetas:
            texto = f"📁  {c['nombre']}  ({c['conteo']})"
            item = QListWidgetItem(texto)
            item.setData(Qt.UserRole, c['nombre'])
            self.lista_carpetas.addItem(item)

    def _refrescar_duplicados(self):
        self.arbol_dup.clear()
        if not self.organizador.grupos_duplicados:
            item = QTreeWidgetItem(["No hay duplicados"])
            item.setForeground(0, QColor(100, 100, 100))
            self.arbol_dup.addTopLevelItem(item)
            return

        for i, grupo in enumerate(self.organizador.grupos_duplicados):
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


def main():
    app = QApplication(sys.argv)
    app.setStyle('Fusion')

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
