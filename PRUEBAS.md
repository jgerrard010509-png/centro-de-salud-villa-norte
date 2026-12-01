# Pruebas manuales para la exposición

Estas pruebas se pueden realizar directamente en la aplicación.

| Prueba | Acción | Resultado esperado |
|---|---|---|
| Inicio de sesión | Usar `admin / admin123` | Ingresa como administrador |
| Registro de paciente | Registrar un paciente con DNI de 8 dígitos | Se crea un código PAC |
| Validación de DNI | Ingresar un DNI con menos de 8 dígitos | Se muestra un mensaje de error |
| Programar cita | Seleccionar paciente, especialidad, fecha y hora | Se crea un código CIT |
| Cancelar cita | Seleccionar una cita programada | Cambia a estado Cancelada |
| Registrar atención | Seleccionar paciente y especialidad | Se crea un código ATE |
| Exportación | Guardar un registro | Se actualizan los tres TXT |
| Persistencia | Cerrar y volver a abrir | Se cargan los datos desde JSON |
| Reporte | Abrir reporte semanal | Se muestra el resumen de atenciones |

## Datos de demostración

El proyecto incluye datos ficticios para poder mostrar rápidamente pacientes,
citas y atenciones durante la exposición.
