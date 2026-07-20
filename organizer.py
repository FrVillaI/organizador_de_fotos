import hashlib
import shutil
from pathlib import Path
from PIL import Image

# Categorías de archivos soportadas y sus extensiones.
# El orden aquí define el orden en que se muestran en el menú "Tipos".
CATEGORIAS = {
    'Imágenes': {
        '.jpg', '.jpeg', '.png', '.gif', '.bmp',
        '.webp', '.tiff', '.tif', '.ico',
    },
    'PDF': {'.pdf'},
    'Documentos': {'.doc', '.docx', '.odt', '.rtf', '.txt', '.md'},
    'Hojas de cálculo': {'.xls', '.xlsx', '.ods', '.csv'},
    'Presentaciones': {'.ppt', '.pptx', '.odp'},
    'Comprimidos': {'.zip', '.rar', '.7z', '.tar', '.gz'},
    'Audio': {'.mp3', '.wav', '.flac', '.ogg', '.m4a', '.aac'},
    'Video': {'.mp4', '.mkv', '.avi', '.mov', '.wmv', '.webm'},
}

# Color representativo por categoría (RGB) para los íconos genéricos.
COLORES_CATEGORIA = {
    'Imágenes': (76, 175, 80),
    'PDF': (229, 57, 53),
    'Documentos': (33, 150, 243),
    'Hojas de cálculo': (67, 160, 71),
    'Presentaciones': (245, 124, 0),
    'Comprimidos': (142, 124, 195),
    'Audio': (0, 172, 193),
    'Video': (216, 27, 96),
    'Otros': (120, 120, 120),
}

# Extensiones de imagen: las únicas que generan una miniatura real.
EXT_IMAGENES = CATEGORIAS['Imágenes']

TAM_THUMBNAIL = (150, 150)

# Mapa inverso extensión -> categoría.
_EXT_A_CATEGORIA = {}
for _cat, _exts in CATEGORIAS.items():
    for _e in _exts:
        _EXT_A_CATEGORIA[_e] = _cat


def categoria_de(ext):
    """Devuelve la categoría de una extensión (con punto), u 'Otros'."""
    return _EXT_A_CATEGORIA.get(ext.lower(), 'Otros')


def escanear_carpeta(ruta):
    """Escanea SOLO la carpeta indicada (no recursivo).

    Devuelve los archivos que están directamente dentro de `ruta`,
    ignorando las subcarpetas: así solo se listan los archivos de la
    ruta seleccionada para organizarlos, sin mezclar otros orígenes.

    Recoge cualquier archivo con extensión y le asigna su categoría.
    El filtrado por tipo se hace después, en la capa de presentación.
    """
    archivos = []
    carpeta = Path(ruta)
    for archivo in carpeta.iterdir():
        if archivo.is_file():
            ext = archivo.suffix.lower()
            if not ext:
                continue
            stat = archivo.stat()
            archivos.append({
                'ruta': str(archivo),
                'nombre': archivo.name,
                'tamano': stat.st_size,
                'modificado': stat.st_mtime,
                'ext': ext,
                'categoria': categoria_de(ext),
            })
    return archivos


def calcular_hash(ruta, limite=None):
    """Calcula hash MD5 de un archivo.

    Si `limite` es un número de bytes, solo se hashea ese prefijo del
    archivo (hash parcial rápido para descartar candidatos sin leerlo
    entero). Si es None, se hashea el contenido completo.
    """
    h = hashlib.md5()
    with open(ruta, 'rb') as f:
        if limite is None:
            for bloque in iter(lambda: f.read(65536), b''):
                h.update(bloque)
        else:
            restante = limite
            while restante > 0:
                bloque = f.read(min(65536, restante))
                if not bloque:
                    break
                h.update(bloque)
                restante -= len(bloque)
    return h.hexdigest()


# Tamaño del prefijo usado para el hash parcial de descarte.
HASH_PARCIAL_BYTES = 65536


def detectar_duplicados(archivos, callback_progreso=None, esta_cancelado=None):
    """Detecta archivos duplicados por tamaño y luego hash MD5.

    Devuelve lista de grupos: {hash, fotos, original, copias}

    Optimización en tres fases para minimizar la lectura de disco:
      1. Agrupar por tamaño (sin leer contenido).
      2. Dentro de cada grupo, hash parcial (primeros bytes).
      3. Solo si el hash parcial coincide, hash completo.

    Parámetros opcionales para ejecución en segundo plano:
      - callback_progreso(hechos, total): se llama al avanzar.
      - esta_cancelado(): si devuelve True, se aborta y se devuelve [].
    """
    def cancelado():
        return esta_cancelado is not None and esta_cancelado()

    # Fase 1: pre-filtro por tamaño (barato, no lee archivos).
    por_tamano = {}
    for f in archivos:
        por_tamano.setdefault(f['tamano'], []).append(f)

    candidatos = [g for g in por_tamano.values() if len(g) >= 2]
    # Cada archivo candidato se hashea como máximo dos veces (parcial + total);
    # usamos el conteo parcial para reportar progreso.
    total = sum(len(g) for g in candidatos)
    hechos = 0
    if callback_progreso is not None:
        callback_progreso(hechos, total)

    grupos = []
    for grupo in candidatos:
        # Fase 2: agrupar por hash parcial.
        por_parcial = {}
        for f in grupo:
            if cancelado():
                return []
            hp = calcular_hash(f['ruta'], limite=HASH_PARCIAL_BYTES)
            por_parcial.setdefault(hp, []).append(f)
            hechos += 1
            if callback_progreso is not None:
                callback_progreso(hechos, total)

        # Fase 3: hash completo solo donde el parcial colisiona.
        for subgrupo in por_parcial.values():
            if len(subgrupo) < 2:
                continue
            por_hash = {}
            for f in subgrupo:
                if cancelado():
                    return []
                h = calcular_hash(f['ruta'])
                por_hash.setdefault(h, []).append(f)
            for h, hgrupo in por_hash.items():
                if len(hgrupo) > 1:
                    grupos.append({
                        'hash': h,
                        'fotos': hgrupo,
                        'original': hgrupo[0],
                        'copias': hgrupo[1:],
                    })
    return grupos


def generar_thumbnail(ruta, tamano=TAM_THUMBNAIL):
    """Genera un thumbnail PIL de una imagen."""
    try:
        img = Image.open(ruta)
        img.thumbnail(tamano, Image.Resampling.LANCZOS)
        return img
    except Exception:
        return None


# ---- Vista previa de PDF y documentos ----

# Extensiones de texto plano que se pueden leer directamente.
EXT_TEXTO = {'.txt', '.md', '.csv', '.log'}


def renderizar_pdf(ruta, pagina=0, ancho_max=800):
    """Renderiza una página de un PDF como imagen PIL.

    Devuelve (imagen_PIL, num_paginas) o (None, 0) si falla.
    """
    try:
        import fitz  # PyMuPDF
    except ImportError:
        return None, 0
    try:
        doc = fitz.open(ruta)
        total = doc.page_count
        if total == 0:
            doc.close()
            return None, 0
        pagina = max(0, min(pagina, total - 1))
        pag = doc.load_page(pagina)
        # Escalar para que el ancho no supere ancho_max.
        rect = pag.rect
        zoom = ancho_max / rect.width if rect.width else 1.0
        matriz = fitz.Matrix(zoom, zoom)
        pix = pag.get_pixmap(matrix=matriz, alpha=False)
        img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        doc.close()
        return img, total
    except Exception:
        return None, 0


def extraer_texto(ruta, max_caracteres=20000):
    """Extrae texto de un archivo de texto plano o Word (.docx).

    Devuelve el texto (recortado a max_caracteres) o None si no se puede.
    """
    ext = Path(ruta).suffix.lower()
    try:
        if ext in EXT_TEXTO:
            with open(ruta, 'r', encoding='utf-8', errors='replace') as f:
                return f.read(max_caracteres)
        if ext == '.docx':
            import docx  # python-docx
            doc = docx.Document(ruta)
            partes = []
            total = 0
            for parrafo in doc.paragraphs:
                partes.append(parrafo.text)
                total += len(parrafo.text) + 1
                if total >= max_caracteres:
                    break
            return '\n'.join(partes)
    except Exception:
        return None
    return None


class SmartFile:
    """Lógica backend de SmartFile (escaneo, hash y movimiento de archivos)."""

    def __init__(self):
        self.ruta_actual = None
        self.todas_las_fotos = []
        self.grupos_duplicados = []
        self.conjunto_copias = set()
        self.log_movimientos = []
        self.MAX_DESHACER = 3

    def cargar_carpeta(self, ruta):
        """Escanea una carpeta (rápido). NO detecta duplicados.

        La detección de duplicados es costosa (lee el contenido de los
        archivos) y debe ejecutarse aparte, idealmente en segundo plano,
        con `analizar_duplicados`. Así la interfaz no se congela.
        """
        self.ruta_actual = ruta
        self.todas_las_fotos = escanear_carpeta(ruta)

        # Estado de duplicados vacío hasta que se ejecute el análisis.
        self.grupos_duplicados = []
        self.conjunto_copias = set()
        self.log_movimientos = []

        return {
            'total': len(self.todas_las_fotos),
        }

    def analizar_duplicados(self, callback_progreso=None, esta_cancelado=None):
        """Detecta duplicados sobre los archivos ya escaneados.

        Pensado para ejecutarse en un hilo en segundo plano. Guarda el
        resultado en el estado del gestor y devuelve un resumen.
        """
        grupos = detectar_duplicados(
            self.todas_las_fotos,
            callback_progreso=callback_progreso,
            esta_cancelado=esta_cancelado,
        )
        self.grupos_duplicados = grupos
        self.conjunto_copias = set()
        for g in grupos:
            for p in g['copias']:
                self.conjunto_copias.add(p['ruta'])

        return {
            'grupos_dup': len(grupos),
            'total_copias': sum(len(g['copias']) for g in grupos),
        }

    def extensiones_presentes(self):
        """Devuelve dict {categoria: [extensiones ordenadas]} presentes.

        Solo incluye categorías que realmente tienen archivos en la carga,
        en el orden definido por CATEGORIAS (con 'Otros' al final).
        """
        pres = {}
        for a in self.todas_las_fotos:
            pres.setdefault(a['categoria'], set()).add(a['ext'])

        orden = list(CATEGORIAS.keys()) + ['Otros']
        return {cat: sorted(pres[cat]) for cat in orden if cat in pres}

    def es_copia_duplicado(self, ruta):
        """True si esta ruta es una copia (no original) en un grupo duplicado."""
        return ruta in self.conjunto_copias

    def obtener_grupo_duplicado(self, ruta):
        """Devuelve el grupo duplicado al que pertenece esta ruta (como copia)."""
        for g in self.grupos_duplicados:
            for p in g['copias']:
                if p['ruta'] == ruta:
                    return g
        return None

    def obtener_pagina_fotos(self, pagina=0, tam_pagina=25,
                             busqueda='', orden='nombre', filtro='todos',
                             extensiones=None):
        """Devuelve (archivos_pagina, total_paginas, total_filtrados)."""
        fotos = self.todas_las_fotos.copy()

        # Filtro por tipo de archivo (extensiones seleccionadas)
        if extensiones is not None:
            fotos = [f for f in fotos if f['ext'] in extensiones]

        # Filtro por búsqueda
        if busqueda:
            busq = busqueda.lower()
            fotos = [f for f in fotos if busq in f['nombre'].lower()]

        # Filtro por modo duplicados
        if filtro == 'duplicados':
            dup_paths = set()
            for g in self.grupos_duplicados:
                for p in g['fotos']:
                    dup_paths.add(p['ruta'])
            fotos = [f for f in fotos if f['ruta'] in dup_paths]
        elif filtro == 'sin_duplicados':
            dup_paths = set()
            for g in self.grupos_duplicados:
                for p in g['fotos']:
                    dup_paths.add(p['ruta'])
            fotos = [f for f in fotos if f['ruta'] not in dup_paths]

        # Orden
        if orden == 'nombre':
            fotos.sort(key=lambda f: f['nombre'].lower())
        elif orden == 'fecha':
            fotos.sort(key=lambda f: f['modificado'], reverse=True)
        elif orden == 'tamano':
            fotos.sort(key=lambda f: f['tamano'], reverse=True)

        total = len(fotos)
        total_paginas = max(1, (total + tam_pagina - 1) // tam_pagina)
        pagina = max(0, min(pagina, total_paginas - 1))

        inicio = pagina * tam_pagina
        fin = inicio + tam_pagina
        return fotos[inicio:fin], total_paginas, total

    def mover_fotos_a_carpeta(self, rutas_origen, nombre_carpeta):
        """Mueve archivos a una subcarpeta. Devuelve [(src, dst), ...]."""
        carpeta_dest = Path(self.ruta_actual) / nombre_carpeta
        carpeta_dest.mkdir(parents=True, exist_ok=True)

        movidos = []
        for src in rutas_origen:
            src_path = Path(src)
            if not src_path.exists():
                continue
            dst_path = carpeta_dest / src_path.name
            contador = 1
            while dst_path.exists():
                dst_path = carpeta_dest / f"{src_path.stem}_{contador}{src_path.suffix}"
                contador += 1
            shutil.move(str(src_path), str(dst_path))
            movidos.append((str(src_path), str(dst_path)))

        if movidos:
            self.log_movimientos.insert(0, movidos)
            if len(self.log_movimientos) > self.MAX_DESHACER:
                self.log_movimientos.pop()

        return movidos

    def deshacer(self):
        """Deshace el último movimiento. Devuelve [(origen, destino), ...] o None."""
        if not self.log_movimientos:
            return None
        movimientos = self.log_movimientos.pop(0)
        deshechos = []
        for src, dst in movimientos:
            dst_path = Path(dst)
            if dst_path.exists():
                src_path = Path(src)
                src_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(dst_path), str(src_path))
                deshechos.append((dst, src))
        return deshechos

    def crear_carpeta(self, nombre):
        """Crea una nueva carpeta dentro de la ruta actual."""
        carpeta = Path(self.ruta_actual) / nombre
        carpeta.mkdir(parents=True, exist_ok=True)
        return str(carpeta)

    def obtener_carpetas_destino(self):
        """Devuelve lista de carpetas destino con conteo de archivos."""
        if not self.ruta_actual:
            return []
        carpetas = []
        base = Path(self.ruta_actual)
        for item in base.iterdir():
            if item.is_dir() and not item.name.startswith('.'):
                conteo = sum(
                    1 for f in item.rglob('*') if f.is_file()
                )
                carpetas.append({
                    'nombre': item.name,
                    'ruta': str(item),
                    'conteo': conteo
                })
        return carpetas
