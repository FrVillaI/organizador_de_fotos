# Organizador de Fotos

Aplicación de escritorio para organizar grandes cantidades de fotos de forma visual y eficiente. Ideal cuando tienes cientos o miles de fotos mezcladas (viajes, cumpleaños, eventos) y necesitas clasificarlas en carpetas sin hacerlo una por una.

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
cd organizador_fotos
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
│  [📂 Abrir Carpeta]  [↩ Deshacer]                          │
├────────────────────────────────┬────────────────────────────┤
│  [Buscar...] [Orden: ▼]        │                           │
│  Mostrar: [25▼] [Filtro: ▼]    │  [+ Nueva carpeta...]     │
│                                │                            │
│  ┌────┐ ┌────┐ ┌────┐ ┌────┐  │  📁 Viaje Roma      [12]  │
│  │foto│ │foto│ │foto│ │foto│  │  📁 Cumple Juanito  [8]   │
│  └────┘ └────┘ └────┘ └────┘  │  📁 Cumple Pedrito  [5]   │
│  ┌────┐ ┌────┐ ┌────┐ ┌────┐  │  📁 Playa 2024      [3]   │
│  │foto│ │foto│ │foto│ │foto│  │  ═══════════════════════   │
│  └────┘ └────┘ └────┘ └────┘  │  Duplicados:              │
│  ┌────┐ ┌────┐ ┌────┐ ┌────┐  │  ▼ Grupo 1: playa ×3     │
│  │foto│ │foto│ │foto│ │foto│  │  ▼ Grupo 2: selfie ×2    │
│  └────┘ └────┘ └────┘ └────┘  │                            │
│                                │                            │
│  ◀ Anterior  Pág 1 de 34  Siguiente ▶                      │
├────────────────────────────────┴────────────────────────────┤
│  ✅ 850 fotos cargadas  |  12 grupos duplicados  |  ↩ (2/3) │
└─────────────────────────────────────────────────────────────┘
```

### Panel izquierdo — Fotos

- Grilla con thumbnails de 150×150 píxeles
- **25 fotos por página** por defecto (configurable a 30, 40 o 50)
- Paginación con botones ◀ Anterior / Siguiente ▶
- **Selección**: Click normal, Shift+click (rango), Ctrl+click (múltiple)
- **Doble click**: Abre la foto en el visor predeterminado del sistema
- **Fotos asignadas**: Se muestran semi-transparentes con el nombre de la carpeta destino en verde
- **Duplicados**: Badge naranja en las copias

### Panel derecho — Carpetas

- **Crear carpetas**: Escribe un nombre y presiona Enter o haz clic en +
- **Asignar fotos**: Selecciona fotos y haz clic en una carpeta
- **Arrastrar y soltar**: Arrastra fotos desde el grid y suéltalas sobre una carpeta
- **Conteo**: Cada carpeta muestra cuántas fotos contiene
- **Atajo de teclado**: Teclas `1` a `9` para las primeras 9 carpetas

### Panel de duplicados

- Lista colapsable con todos los grupos de fotos duplicadas detectados
- Cada grupo muestra el original (★) y las copias (○)
- Las copias ya asignadas se marcan con (✓)

### Barra de estado

- Mensaje de estado (última acción realizada)
- Conteo total de fotos
- Grupos duplicados detectados
- Estado del deshacer: `↩ Deshacer (2/3)` — indica cuántos movimientos quedan por deshacer

---

## Controles y atajos

| Acción | Ratón | Teclado |
|--------|-------|---------|
| Abrir carpeta | Botón "📂 Abrir Carpeta" | `Ctrl + O` |
| Seleccionar foto | Click | — |
| Seleccionar rango | Shift + Click | — |
| Seleccionar múltiples | Ctrl + Click | — |
| Asignar a carpeta | Click en carpeta | `1` a `9` |
| Arrastrar a carpeta | Drag & drop | — |
| Vista previa | Doble click | — |
| Deshacer | Botón "↩ Deshacer" | `Ctrl + Z` |
| Crear carpeta | Click "+" o Enter | — |
| Paginar | Botones ◀ ▶ | — |
| Buscar | Escribir en campo de búsqueda | — |

---

## Flujo de trabajo típico

1. Abre la carpeta que contiene todas tus fotos mezcladas
2. La app escanea y detecta automáticamente los duplicados
3. Navega por las páginas de fotos
4. Crea carpetas para cada categoría (Viaje Roma, Cumple Juanito, etc.)
5. Selecciona fotos (con click, Shift+click o Ctrl+click)
6. Haz clic en la carpeta destino para asignarlas (o arrastra, o presiona `1`-`9`)
7. Si hay duplicados, la app te pregunta cómo manejarlos
8. Si te equivocas, presiona `Ctrl + Z` para deshacer (hasta 3 movimientos atrás)

---

## Manejo de duplicados

### Detección

Al cargar una carpeta, la app:

1. Agrupa las fotos por **tamaño de archivo** (filtro rápido)
2. Solo si dos fotos tienen el mismo tamaño, calcula el **hash MD5** de ambas
3. Si el hash coincide, son duplicadas (mismo contenido, nombre diferente)

### Visualización

- La primera foto de cada grupo se muestra normalmente
- Las copias duplicadas tienen un badge naranja
- El filtro "Solo duplicados" permite ver únicamente las fotos duplicadas
- El panel derecho muestra todos los grupos en un árbol colapsable

### Al mover fotos con duplicados

Aparece un diálogo con tres opciones:

- **Mover todas**: Mueve originales y copias a la carpeta destino
- **Mover solo originales**: Ignora las copias duplicadas
- **Preguntar una por una**: Revisa cada copia individualmente

### Si el original ya fue movido antes

Cuando una copia se intenta mover pero su original ya está en otra carpeta, la app pregunta:

- Moverla también a la carpeta del original
- Moverla a la carpeta actual
- No moverla

---

## Deshacer

- Guarda un historial de los **últimos 3 movimientos**
- Cada movimiento puede incluir varias fotos (se deshacen todas juntas)
- `Ctrl + Z` o botón "↩ Deshacer" para revertir
- La barra de estado indica cuántos movimientos quedan: `↩ (2/3)`
- Al realizar un cuarto movimiento, el más antiguo se descarta

---

## Estructura del proyecto

```
organizador_fotos/
├── main.py              # Interfaz de usuario (PySide6)
├── organizer.py         # Lógica backend (escaneo, hash, mover)
├── requirements.txt     # Dependencias
└── README.md            # Documentación
```

### main.py

Contiene toda la interfaz gráfica:

- `VentanaPrincipal` — Ventana principal con splitter, toolbar y status bar
- `GrillaFotosWidget` — Grid de fotos con soporte para drag
- `ListaCarpetasWidget` — Lista de carpetas que acepta drops
- `DialogoDuplicados` — Diálogo para elegir qué hacer con duplicados
- `DialogoOriginalMovido` — Diálogo cuando el original ya fue movido

### organizer.py

Contiene la lógica de negocio:

- `escanear_carpeta()` — Escanea recursivamente buscando imágenes
- `calcular_hash()` — Calcula hash MD5 de un archivo
- `detectar_duplicados()` — Agrupa fotos duplicadas por tamaño + hash
- `generar_thumbnail()` — Genera thumbnail con Pillow
- `Organizador` — Clase principal que coordina toda la lógica

### Formatos de imagen soportados

`.jpg` `.jpeg` `.png` `.gif` `.bmp` `.webp` `.tiff` `.tif` `.ico`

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

**No se ven los thumbnails de algunas fotos**

Algunos formatos muy antiguos o corruptos pueden no generar thumbnail. La app los muestra como un cuadrado gris.
