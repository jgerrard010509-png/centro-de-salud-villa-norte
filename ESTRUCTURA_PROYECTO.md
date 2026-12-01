# Estructura del proyecto

## Código principal

`centro_salud.py` contiene la aplicación completa.

### Entidades
- `Paciente`
- `HistoriaClinica`
- `CitaMedica`
- `Atencion`

### Persistencia
- `RepositorioJSON`: guarda y carga la información principal.
- `ExportadorTXT`: genera `pacientes.txt`, `citas.txt` y `atenciones.txt`.
- `GestorPersistencia`: coordina el guardado y la exportación.

### Servicios
- `ServicioPacientes`
- `ServicioCitas`
- `ServicioAtenciones`
- `ServicioMantenimiento`

### Validadores
- DNI
- nombres y apellidos
- edad
- fecha y hora de citas

### Interfaz
La interfaz está construida con Tkinter y permite ingresar al sistema según
el rol y utilizar las opciones disponibles.

## Flujo básico

1. Se inicia la aplicación.
2. Se cargan los datos desde `datos_salud.json`, si existe.
3. Se exportan los datos a los tres archivos TXT.
4. El usuario ingresa según su rol.
5. Las operaciones de registro actualizan el JSON y los TXT.
