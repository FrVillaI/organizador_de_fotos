import hashlib
import shutil
from pathlib import Path
from PIL import Image

EXT_IMAGENES = {
    '.jpg', '.jpeg', '.png', '.gif', '.bmp',
    '.webp', '.tiff', '.tif', '.ico'
}

TAM_THUMBNAIL = (150, 150)


def escanear_carpeta(ruta):
    """Escanea recursivamente una carpeta y devuelve lista de fotos."""
    imagenes = []
    carpeta = Path(ruta)
    for archivo in carpeta.rglob('*'):
        if archivo.is_file() and archivo.suffix.lower() in EXT_IMAGENES:
            stat = archivo.stat()
            imagenes.append({
                'ruta': str(archivo),
                'nombre': archivo.name,
                'tamano': stat.st_size,
                'modificado': stat.st_mtime,
                'ext': archivo.suffix.lower(),
            })
    return imagenes


def calcular_hash(ruta):
    """Calcula hash MD5 de un archivo."""
    h = hashlib.md5()
    with open(ruta, 'rb') as f:
        for bloque in iter(lambda: f.read(65536), b''):
            h.update(bloque)
    return h.hexdigest()


def detectar_duplicados(fotos):
    """Detecta fotos duplicadas por tamaño y luego hash MD5.
    Devuelve lista de grupos: {hash, fotos, original, copias}"""
    # Pre-filtro por tamaño
    por_tamano = {}
    for f in fotos:
        por_tamano.setdefault(f['tamano'], []).append(f)

    grupos = []
    for tam, grupo in por_tamano.items():
        if len(grupo) < 2:
            continue
        por_hash = {}
        for f in grupo:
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


class Organizador:
    """Lógica backend del organizador de fotos."""

    def __init__(self):
        self.ruta_actual = None
        self.todas_las_fotos = []
        self.grupos_duplicados = []
        self.conjunto_copias = set()
        self.log_movimientos = []
        self.MAX_DESHACER = 3

    def cargar_carpeta(self, ruta):
        """Carga una carpeta y escanea todas las fotos."""
        self.ruta_actual = ruta
        self.todas_las_fotos = escanear_carpeta(ruta)
        self.grupos_duplicados = detectar_duplicados(self.todas_las_fotos)

        self.conjunto_copias = set()
        for g in self.grupos_duplicados:
            for p in g['copias']:
                self.conjunto_copias.add(p['ruta'])

        self.log_movimientos = []

        return {
            'total': len(self.todas_las_fotos),
            'grupos_dup': len(self.grupos_duplicados),
            'total_copias': sum(len(g['copias']) for g in self.grupos_duplicados),
        }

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
                             busqueda='', orden='nombre', filtro='todos'):
        """Devuelve (fotos_pagina, total_paginas, total_filtradas)."""
        fotos = self.todas_las_fotos.copy()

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
        """Mueve fotos a una subcarpeta. Devuelve [(src, dst), ...]."""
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
        """Devuelve lista de carpetas destino con conteo de fotos."""
        if not self.ruta_actual:
            return []
        carpetas = []
        base = Path(self.ruta_actual)
        for item in base.iterdir():
            if item.is_dir() and not item.name.startswith('.'):
                conteo = sum(
                    1 for f in item.rglob('*')
                    if f.is_file() and f.suffix.lower() in EXT_IMAGENES
                )
                carpetas.append({
                    'nombre': item.name,
                    'ruta': str(item),
                    'conteo': conteo
                })
        return carpetas
