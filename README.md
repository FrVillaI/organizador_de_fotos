# SmartFile

Aplicación de escritorio para organizar grandes cantidades de archivos de forma visual y eficiente. Ideal cuando tienes cientos o miles de archivos mezclados (fotos, PDF, documentos de Word, hojas de cálculo, música, etc.) y necesitas clasificarlos en carpetas sin hacerlo uno por uno.

Puedes elegir **qué tipos de archivo organizar** desde el botón **🗂 Tipos** de la barra superior: marca categorías completas (Imágenes, PDF, Documentos…) o extensiones individuales (`.pdf`, `.docx`, `.xlsx`…) y la grilla se filtra al instante.

![Vista del programa SmartFile](img/demo.png)

---

## Requisitos

- Windows, macOS o Linux
- Python 3.10 o superior
- PySide6 >= 6.5.0
- Pillow >= 10.0.0

## Instalación

```bash
pip install -r requirements.txt
```

Si `pip` no funciona, usa el lanzador de Python:

```bash
py -m pip install -r requirements.txt
```

## Uso

```bash
cd SmartFile
python main.py
```

O en Windows si `python` no está disponible:

```bash
py main.py
```

---

## Interfaz

```
┌─────────────────────────────────────────────────────────────┐
│  [📂 Abrir Carpeta]  [↩ Deshacer]  [🗂 Tipos (6/8) ▾]      │
├────────────────────────────────┬────────────────────────────┤
│  [Buscar...] [Orden: ▼]        │                           │
│  Mostrar: [25▼] [Filtro: ▼]    │  [+ Nueva carpeta...]     │
│                                │                            │
│  ┌────┐ ┌────┐ ┌────┐ ┌────┐  │  📁 Viaje Roma      [12]  │
│  │foto│ │PDF │ │DOCX│ │foto│  │  📁 Facturas        [8]   │
│  └────┘ └────┘ └────┘ └────┘  │  📁 Cumple Pedrito  [5]   │
│  ┌────┐ ┌────┐ ┌────┐ ┌────┐  │  📁 Playa 2024      [3]   │
│  │XLSX│ │foto│ │MP3 │ │foto│  │  ═══════════════════════   │
│  └────┘ └────┘ └────┘ └────┘  │  Duplicados:              │
│  ┌────┐ ┌────┐ ┌────┐ ┌────┐  │  ▼ Grupo 1: playa ×3     │
│  │foto│ │PDF │ │foto│ │TXT │  │  ▼ Grupo 2: informe ×2   │
│  └────┘ └────┘ └────┘ └────┘  │                            │
│                                │                            │
│  ◀ Anterior  Pág 1 de 34  Siguiente ▶                      │
├────────────────────────────────┴────────────────────────────┤
│  ✅ 850 archivos cargados  | 12 grupos duplicados | ↩ (2/3) │
└─────────────────────────────────────────────────────────────┘
```

### Selector de tipos — 🗂 Tipos

- Botón en la barra superior que abre un menú con casillas
- Cada **categoría** presente en la carpeta (Imágenes, PDF, Documentos, Hojas de cálculo, Presentaciones, Comprimidos, Audio, Video…) y, debajo, sus **extensiones individuales**
- Marca una categoría para activar todas sus extensiones, o afina extensión por extensión
- El menú permanece abierto mientras marcas varios tipos; la grilla se filtra al instante
- El botón indica cuántas extensiones están activas: `Tipos (6/8)`
- Atajos: **Seleccionar todo** / **Quitar todo** al final del menú
- Por defecto se activan todos los tipos conocidos (la categoría "Otros" queda desmarcada)

### Panel izquierdo — Archivos

- Grilla con miniaturas de 150×150 píxeles
- Las imágenes muestran una **vista previa real**; el resto de archivos, un **ícono con su extensión** (`PDF`, `DOCX`, `MP3`…) coloreado por categoría
- **25 archivos por página** por defecto (configurable a 30, 40 o 50)
- Paginación con botones ◀ Anterior / Siguiente ▶
- **Selección**: Click normal, Shift+click (rango), Ctrl+click (múltiple)
- **Doble click**: Abre el archivo con la aplicación predeterminada del sistema
- **Archivos asignados**: Se muestran semi-transparentes con el nombre de la carpeta destino en verde
- **Duplicados**: Badge naranja en las copias

### Panel derecho — Carpetas

- **Crear carpetas**: Escribe un nombre y presiona Enter o haz clic en +
- **Asignar archivos**: Selecciona archivos y haz clic en una carpeta
- **Arrastrar y soltar**: Arrastra archivos desde el grid y suéltalos sobre una carpeta
- **Conteo**: Cada carpeta muestra cuántos archivos contiene
- **Atajo de teclado**: Teclas `1` a `9` para las primeras 9 carpetas

### Panel de duplicados

- Lista colapsable con todos los grupos de archivos duplicados detectados
- Cada grupo muestra el original (★) y las copias (○)
- Las copias ya asignadas se marcan con (✓)

### Barra de estado

- Mensaje de estado (última acción realizada)
- Conteo total de archivos
- Grupos duplicados detectados
- Estado del deshacer: `↩ Deshacer (2/3)` — indica cuántos movimientos quedan por deshacer

---

## Controles y atajos

| Acción | Ratón | Teclado |
|--------|-------|---------|
| Abrir carpeta | Botón "📂 Abrir Carpeta" | `Ctrl + O` |
| Elegir tipos de archivo | Botón "🗂 Tipos" | — |
| Seleccionar archivo | Click | — |
| Seleccionar rango | Shift + Click | — |
| Seleccionar múltiples | Ctrl + Click | — |
| Asignar a carpeta | Click en carpeta | `1` a `9` |
| Arrastrar a carpeta | Drag & drop | — |
| Abrir archivo | Doble click | — |
| Deshacer | Botón "↩ Deshacer" | `Ctrl + Z` |
| Crear carpeta | Click "+" o Enter | — |
| Paginar | Botones ◀ ▶ | — |
| Buscar | Escribir en campo de búsqueda | — |

---

## Flujo de trabajo típico

1. Abre la carpeta que contiene todos tus archivos mezclados
2. La app escanea y detecta automáticamente los duplicados
3. (Opcional) Usa **🗂 Tipos** para elegir qué tipos de archivo quieres organizar
4. Navega por las páginas de archivos
5. Crea carpetas para cada categoría (Viaje Roma, Facturas, etc.)
6. Selecciona archivos (con click, Shift+click o Ctrl+click)
7. Haz clic en la carpeta destino para asignarlos (o arrastra, o presiona `1`-`9`)
8. Si hay duplicados, la app te pregunta cómo manejarlos
9. Si te equivocas, presiona `Ctrl + Z` para deshacer (hasta 3 movimientos atrás)

---

## Manejo de duplicados

### Detección

Al cargar una carpeta, la app:

1. Agrupa los archivos por **tamaño** (filtro rápido)
2. Solo si dos archivos tienen el mismo tamaño, calcula el **hash MD5** de ambos
3. Si el hash coincide, son duplicados (mismo contenido, nombre diferente)

La detección funciona con **cualquier tipo de archivo**, no solo imágenes.

### Visualización

- El primer archivo de cada grupo se muestra normalmente
- Las copias duplicadas tienen un badge naranja
- El filtro "Solo duplicados" permite ver únicamente los archivos duplicados
- El panel derecho muestra todos los grupos en un árbol colapsable

### Al mover archivos con duplicados

Aparece un diálogo con tres opciones:

- **Mover todos**: Mueve originales y copias a la carpeta destino
- **Mover solo originales**: Ignora las copias duplicadas
- **Preguntar una por una**: Revisa cada copia individualmente

### Si el original ya fue movido antes

Cuando una copia se intenta mover pero su original ya está en otra carpeta, la app pregunta:

- Moverlo también a la carpeta del original
- Moverlo a la carpeta actual
- No moverlo

---

## Deshacer

- Guarda un historial de los **últimos 3 movimientos**
- Cada movimiento puede incluir varios archivos (se deshacen todos juntos)
- `Ctrl + Z` o botón "↩ Deshacer" para revertir
- La barra de estado indica cuántos movimientos quedan: `↩ (2/3)`
- Al realizar un cuarto movimiento, el más antiguo se descarta

---

## Estructura del proyecto

```
SmartFile/
├── main.py              # Interfaz de usuario (PySide6)
├── organizer.py         # Lógica backend (escaneo, hash, mover)
├── requirements.txt     # Dependencias
└── README.md            # Documentación
```

### main.py

Contiene toda la interfaz gráfica:

- `VentanaPrincipal` — Ventana principal con splitter, toolbar y status bar
- `MenuTipos` — Menú del selector de tipos que permanece abierto al marcar casillas
- `GrillaFotosWidget` — Grid de archivos con soporte para drag
- `ListaCarpetasWidget` — Lista de carpetas que acepta drops
- `DialogoDuplicados` — Diálogo para elegir qué hacer con duplicados
- `DialogoOriginalMovido` — Diálogo cuando el original ya fue movido

### organizer.py

Contiene la lógica de negocio:

- `CATEGORIAS` — Categorías de archivo y sus extensiones
- `categoria_de()` — Devuelve la categoría de una extensión
- `escanear_carpeta()` — Escanea recursivamente todos los archivos y los categoriza
- `calcular_hash()` — Calcula hash MD5 de un archivo
- `detectar_duplicados()` — Agrupa archivos duplicados por tamaño + hash
- `generar_thumbnail()` — Genera la vista previa de una imagen con Pillow
- `SmartFile` — Clase principal que coordina toda la lógica (incluye `extensiones_presentes()` para el selector de tipos)

### Tipos de archivo soportados

El selector agrupa los archivos en estas categorías (puedes activar categorías completas o extensiones sueltas):

| Categoría | Extensiones |
|-----------|-------------|
| Imágenes | `.jpg` `.jpeg` `.png` `.gif` `.bmp` `.webp` `.tiff` `.tif` `.ico` |
| PDF | `.pdf` |
| Documentos | `.doc` `.docx` `.odt` `.rtf` `.txt` `.md` |
| Hojas de cálculo | `.xls` `.xlsx` `.ods` `.csv` |
| Presentaciones | `.ppt` `.pptx` `.odp` |
| Comprimidos | `.zip` `.rar` `.7z` `.tar` `.gz` |
| Audio | `.mp3` `.wav` `.flac` `.ogg` `.m4a` `.aac` |
| Video | `.mp4` `.mkv` `.avi` `.mov` `.wmv` `.webm` |
| Otros | Cualquier otra extensión (desmarcada por defecto) |

> Solo las imágenes generan una vista previa real; el resto de tipos se muestran con un ícono que indica su extensión.

---

## Solución de problemas

**Error: `pip` no se reconoce como comando**

Usa el lanzador de Python:

```bash
py -m pip install -r requirements.txt
```

**Error: "Python was not found"**

Deshabilita el alias de la Microsoft Store o usa `py` en su lugar:

```bash
py main.py
```

**La app se ve demasiado pequeña/ grande**

Ajusta el tamaño de la ventana arrastrando los bordes. El splitter central también es ajustable.

**No se ven las vistas previas de algunas imágenes**

Algunos formatos muy antiguos o corruptos pueden no generar la vista previa. En ese caso la app muestra un ícono genérico. Los archivos que no son imágenes (PDF, Word, Excel…) siempre se muestran con un ícono que indica su extensión, no con una vista previa.
