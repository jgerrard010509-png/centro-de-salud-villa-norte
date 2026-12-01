"""Centro de Salud Villa del Norte - version SOLID compacta (datos ficticios).

SRP: una clase = una responsabilidad (entidades, validadores, servicios, persistencia, pantallas).
OCP: se agregan Reportes, Exportadores, Validadores u OpcionMenu nuevas sin modificar lo existente.
LSP: Rol, Reporte, OpcionMenu y Validador se pueden sustituir por sus subclases.
ISP: interfaces pequenas (LectorDatos, GuardadorDatos, Exportador, Limpiable, Hasheador, ...).
DIP: los servicios reciben abstracciones; las clases concretas se crean solo en main().
"""
import hashlib
import hmac
import json
import tkinter as tk
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from tkinter import ttk, messagebox

ARCHIVO = Path(__file__).with_name("datos_salud.json")
ESPECIALIDADES = ["Medicina general", "Obstetricia", "Topico"]
CLAVE_DNI = b"clave-academica-centro-salud-2026"  # solo demostracion
FUENTE = "Segoe UI"


# ===================== 1. ENTIDADES (SRP: solo datos) =====================
@dataclass
class HistoriaClinica:
    codigo: str
    atenciones: list


@dataclass
class Paciente:
    codigo: str
    nombres: str
    apellidos: str
    edad: int
    dni_hash: str
    dni_mascara: str
    historia: HistoriaClinica = None

    def __post_init__(self):
        self.historia = self.historia or HistoriaClinica(self.codigo, [])


@dataclass
class CitaMedica:
    codigo: str
    paciente_codigo: str
    especialidad: str
    fecha: str
    hora: str
    estado: str = "Programada"


@dataclass
class Atencion:
    codigo: str
    paciente_codigo: str
    especialidad: str
    fecha: str
    descripcion: str


class DatosCentro:
    def __init__(self):
        self.pacientes, self.citas, self.atenciones = [], [], []

    def buscar_paciente(self, codigo):
        return next((p for p in self.pacientes if p.codigo == codigo), None)

    def vaciar(self):
        for lista in (self.pacientes, self.citas, self.atenciones):
            lista.clear()


# ============== 2. ABSTRACCIONES (ISP: interfaces pequenas) ==============
class LectorDatos(ABC):
    @abstractmethod
    def cargar(self, datos): ...


class GuardadorDatos(ABC):
    @abstractmethod
    def guardar(self, datos): ...


class Exportador(ABC):
    @abstractmethod
    def exportar(self, datos): ...


class Limpiable(ABC):
    @abstractmethod
    def limpiar(self): ...


class Hasheador(ABC):
    @abstractmethod
    def proteger(self, dni): ...


class Enmascarador(ABC):
    @abstractmethod
    def enmascarar(self, dni): ...


class Validador(ABC):
    @abstractmethod
    def validar(self, campos):
        """Lanza ValueError si 'campos' (dict) no cumple la regla."""


class Autenticador(ABC):
    @abstractmethod
    def autenticar(self, usuario, clave):
        """Devuelve un Rol o None."""


class Reporte(ABC):
    titulo = "Reporte"

    @abstractmethod
    def generar(self, datos):
        """Devuelve dict: desde, hasta, total_atenciones, pacientes_atendidos."""


# ============ 3. APOYO (SRP) y VALIDADORES (OCP: regla nueva = clase nueva) ============
class HasheadorHMAC(Hasheador):
    def proteger(self, dni):
        return hmac.new(CLAVE_DNI, dni.encode("utf-8"), hashlib.sha256).hexdigest()


class EnmascaradorDNI(Enmascarador):
    def enmascarar(self, dni):
        return "****" + dni[-4:]


class GeneradorCodigo:
    def siguiente(self, elementos, prefijo):
        mayor = max((int(e.codigo.replace(prefijo, "")) for e in elementos), default=0)
        return f"{prefijo}{mayor + 1:03d}"


class CatalogoEspecialidades:
    def __init__(self, nombres):
        self.nombres = list(nombres)

    def normalizar(self, texto):
        return next((n for n in self.nombres if n.lower() == texto.strip().lower()), None)


class ValidadorDNI(Validador):
    def validar(self, campos):
        if not (campos["dni"].isdigit() and len(campos["dni"]) == 8):
            raise ValueError("El DNI debe tener exactamente 8 digitos.")


class ValidadorNombres(Validador):
    def validar(self, campos):
        if not campos["nombres"].strip() or not campos["apellidos"].strip():
            raise ValueError("Los nombres y apellidos son obligatorios.")


class ValidadorEdad(Validador):
    def validar(self, campos):
        if not campos["edad"].isdigit() or not 0 <= int(campos["edad"]) <= 120:
            raise ValueError("Ingrese una edad valida entre 0 y 120.")


class ValidadorFechaHora(Validador):
    def validar(self, campos):
        try:
            fecha = datetime.strptime(campos["fecha"], "%d/%m/%Y").date()
            datetime.strptime(campos["hora"], "%H:%M")
        except ValueError:
            raise ValueError("Fecha u hora incorrecta. Use DD/MM/AAAA y HH:MM.")
        if fecha < date.today():
            raise ValueError("No se puede programar una cita en una fecha pasada.")


# ===================== 4. PERSISTENCIA =====================
class RepositorioJSON(LectorDatos, GuardadorDatos):
    def __init__(self, archivo=ARCHIVO):
        self.archivo = Path(archivo)

    def guardar(self, datos):
        pacientes = []
        for p in datos.pacientes:
            d = {k: v for k, v in vars(p).items() if k != "historia"}
            pacientes.append({**d, "atenciones": p.historia.atenciones})
        contenido = {"pacientes": pacientes,
                     "citas": [asdict(c) for c in datos.citas],
                     "atenciones": [asdict(a) for a in datos.atenciones]}
        self.archivo.write_text(json.dumps(contenido, indent=4, ensure_ascii=False),
                                encoding="utf-8")

    def cargar(self, datos):
        if not self.archivo.exists():
            return False
        try:
            c = json.loads(self.archivo.read_text(encoding="utf-8"))
            for p in c.get("pacientes", []):
                campos = {k: v for k, v in p.items() if k != "atenciones"}
                historia = HistoriaClinica(p["codigo"], p.get("atenciones", []))
                datos.pacientes.append(Paciente(**campos, historia=historia))
            datos.citas.extend(CitaMedica(**x) for x in c.get("citas", []))
            datos.atenciones.extend(Atencion(**x) for x in c.get("atenciones", []))
        except (json.JSONDecodeError, KeyError, TypeError) as error:
            raise RuntimeError("El archivo de datos esta dañado o incompleto.") from error
        return True


class ExportadorTXT(Exportador, Limpiable):
    ARCHIVOS = ("pacientes.txt", "citas.txt", "atenciones.txt")

    def __init__(self, carpeta):
        self.carpeta = Path(carpeta)

    def _escribir(self, nombre, cabecera, lineas, vacio):
        texto = ["CENTRO DE SALUD VILLA DEL NORTE", cabecera, ""] + (lineas or [vacio])
        (self.carpeta / nombre).write_text("\n".join(texto), encoding="utf-8")

    def exportar(self, datos):
        self._escribir("pacientes.txt", "=== PACIENTES REGISTRADOS ===", [
            f"{p.codigo} | {p.nombres} {p.apellidos} | Edad: {p.edad} | DNI: {p.dni_mascara}"
            for p in datos.pacientes], "No hay pacientes registrados.")
        self._escribir("citas.txt", "=== CITAS REGISTRADAS ===", [
            f"{c.codigo} | Paciente: {c.paciente_codigo} | {c.especialidad} | "
            f"{c.fecha} {c.hora} | {c.estado}" for c in datos.citas],
            "No hay citas registradas.")
        self._escribir("atenciones.txt", "=== ATENCIONES REGISTRADAS ===", [
            f"{a.codigo} | Paciente: {a.paciente_codigo} | {a.especialidad} | "
            f"Fecha: {a.fecha} | {a.descripcion}" for a in datos.atenciones],
            "No hay atenciones registradas.")

    def limpiar(self):
        for nombre in self.ARCHIVOS:
            (self.carpeta / nombre).unlink(missing_ok=True)


class GestorPersistencia(GuardadorDatos):
    """Guarda en el repositorio y ejecuta los exportadores (OCP: lista extensible)."""

    def __init__(self, repositorio: GuardadorDatos, exportadores):
        self.repositorio, self.exportadores = repositorio, exportadores

    def guardar(self, datos):
        self.repositorio.guardar(datos)
        self.exportar(datos)

    def exportar(self, datos):
        for e in self.exportadores:
            e.exportar(datos)


# ===================== 5. SERVICIOS (SRP + DIP) =====================
class ServicioPacientes:
    def __init__(self, datos, guardador: GuardadorDatos, hasheador: Hasheador,
                 enmascarador: Enmascarador, generador, val_registro, val_actualizacion):
        self.datos, self.guardador = datos, guardador
        self.hasheador, self.enmascarador, self.generador = hasheador, enmascarador, generador
        self.val_registro, self.val_actualizacion = val_registro, val_actualizacion

    def registrar(self, dni, nombres, apellidos, edad):
        for v in self.val_registro:
            v.validar({"dni": dni, "nombres": nombres, "apellidos": apellidos, "edad": edad})
        dni_hash = self.hasheador.proteger(dni)
        if any(p.dni_hash == dni_hash for p in self.datos.pacientes):
            raise ValueError("Ya existe un paciente registrado con ese DNI.")
        paciente = Paciente(self.generador.siguiente(self.datos.pacientes, "PAC"),
                            nombres.strip(), apellidos.strip(), int(edad),
                            dni_hash, self.enmascarador.enmascarar(dni))
        self.datos.pacientes.append(paciente)
        self.guardador.guardar(self.datos)
        return paciente

    def actualizar(self, codigo, nombres, apellidos, edad):
        paciente = self.datos.buscar_paciente(codigo)
        if not paciente:
            raise ValueError("No se encontro el paciente.")
        for v in self.val_actualizacion:
            v.validar({"nombres": nombres, "apellidos": apellidos, "edad": edad})
        paciente.nombres, paciente.apellidos = nombres.strip(), apellidos.strip()
        paciente.edad = int(edad)
        self.guardador.guardar(self.datos)


class ServicioCitas:
    def __init__(self, datos, guardador: GuardadorDatos, generador,
                 catalogo: CatalogoEspecialidades, validador: Validador):
        self.datos, self.guardador, self.generador = datos, guardador, generador
        self.catalogo, self.validador = catalogo, validador

    def programar(self, paciente_codigo, especialidad, fecha, hora):
        if not self.datos.buscar_paciente(paciente_codigo):
            raise ValueError("El codigo de paciente no existe.")
        especialidad = self.catalogo.normalizar(especialidad)
        if not especialidad:
            raise ValueError("Seleccione una especialidad valida.")
        self.validador.validar({"fecha": fecha, "hora": hora})
        cita = CitaMedica(self.generador.siguiente(self.datos.citas, "CIT"),
                          paciente_codigo, especialidad, fecha, hora)
        self.datos.citas.append(cita)
        self.guardador.guardar(self.datos)
        return cita

    def cancelar(self, codigo):
        for cita in self.datos.citas:
            if cita.codigo == codigo and cita.estado == "Programada":
                cita.estado = "Cancelada"
                self.guardador.guardar(self.datos)
                return True
        return False


class ServicioAtenciones:
    def __init__(self, datos, guardador: GuardadorDatos, generador,
                 catalogo: CatalogoEspecialidades):
        self.datos, self.guardador = datos, guardador
        self.generador, self.catalogo = generador, catalogo

    def registrar(self, paciente_codigo, especialidad, descripcion):
        paciente = self.datos.buscar_paciente(paciente_codigo)
        if not paciente:
            raise ValueError("El codigo de paciente no existe.")
        especialidad = self.catalogo.normalizar(especialidad)
        if not especialidad:
            raise ValueError("Seleccione una especialidad valida.")
        if not descripcion.strip():
            raise ValueError("La descripcion de la atencion es obligatoria.")
        atencion = Atencion(self.generador.siguiente(self.datos.atenciones, "ATE"),
                            paciente_codigo, especialidad, date.today().isoformat(),
                            descripcion.strip())
        self.datos.atenciones.append(atencion)
        paciente.historia.atenciones.append(atencion.codigo)
        hoy = date.today().strftime("%d/%m/%Y")  # la cita de hoy pasa a "Atendida"
        for c in self.datos.citas:
            if (c.paciente_codigo, c.especialidad, c.fecha, c.estado) == (
                    paciente_codigo, especialidad, hoy, "Programada"):
                c.estado = "Atendida"
                break
        self.guardador.guardar(self.datos)
        return atencion


class ServicioMantenimiento:
    def __init__(self, datos, guardador: GuardadorDatos, limpiables):
        self.datos, self.guardador, self.limpiables = datos, guardador, limpiables

    def reiniciar(self):
        self.datos.vaciar()
        self.guardador.guardar(self.datos)
        for limpiable in self.limpiables:
            limpiable.limpiar()


class ReportePorPeriodo(Reporte):
    dias = 1

    def generar(self, datos):
        fin = date.today()
        inicio = fin - timedelta(days=self.dias - 1)
        periodo = [a for a in datos.atenciones if inicio <= date.fromisoformat(a.fecha) <= fin]
        return {"desde": inicio.isoformat(), "hasta": fin.isoformat(),
                "total_atenciones": len(periodo),
                "pacientes_atendidos": len({a.paciente_codigo for a in periodo})}


class ReporteSemanal(ReportePorPeriodo):
    titulo, dias = "Reporte semanal", 7


# Extension sin modificar nada (OCP):
# class ReporteMensual(ReportePorPeriodo):
#     titulo, dias = "Reporte mensual", 30


# ===================== 6. ROLES Y AUTENTICACION (LSP) =====================
class Rol:
    nombre, permisos = "", frozenset()

    def puede(self, opcion):
        return opcion.id in self.permisos


class Administrador(Rol):
    nombre = "Administrador"
    permisos = frozenset({"registrar_paciente", "actualizar_paciente", "ver_pacientes",
                          "programar_cita", "ver_citas", "cancelar_cita",
                          "registrar_atencion", "reporte", "reiniciar"})


class Recepcionista(Rol):
    nombre = "Recepcionista"
    permisos = frozenset({"registrar_paciente", "actualizar_paciente", "ver_pacientes",
                          "programar_cita", "ver_citas", "cancelar_cita"})


class Medico(Rol):
    nombre = "Medico"
    permisos = frozenset({"ver_pacientes", "ver_citas", "registrar_atencion"})


class AutenticadorEnMemoria(Autenticador):
    def __init__(self, cuentas):
        self.cuentas = cuentas  # {usuario: (clave, Rol)}

    def autenticar(self, usuario, clave):
        cuenta = self.cuentas.get(usuario.strip().lower())
        if cuenta and hmac.compare_digest(clave.strip().encode(), cuenta[0].encode()):
            return cuenta[1]
        return None


# ===================== 7. INTERFAZ TKINTER =====================
class PanelContenido:
    def __init__(self, marco, datos):
        self.marco, self.datos = marco, datos

    def limpiar(self):
        for w in self.marco.winfo_children():
            w.destroy()

    def titulo(self, texto, tamano=19):
        ttk.Label(self.marco, text=texto, font=(FUENTE, tamano, "bold")).pack(
            anchor="w", pady=(0, 15))

    def inicio(self):
        self.limpiar()
        self.titulo("Panel principal", 20)
        ttk.Label(self.marco, wraplength=650, font=(FUENTE, 12),
                  text="Seleccione una opción del menú para administrar pacientes, "
                       "citas, atenciones y reportes.").pack(anchor="w")
        resumen = ttk.Frame(self.marco)
        resumen.pack(fill="x", pady=35)
        for nombre, lista in (("Pacientes", self.datos.pacientes),
                              ("Citas", self.datos.citas),
                              ("Atenciones", self.datos.atenciones)):
            caja = ttk.LabelFrame(resumen, text=nombre, padding=20)
            caja.pack(side="left", fill="both", expand=True, padx=5)
            ttk.Label(caja, text=str(len(lista)), font=(FUENTE, 24, "bold")).pack()


class OpcionMenu(ABC):
    """Contrato de toda opcion del menu (OCP + LSP)."""
    id, texto, separada = "", "", False

    @abstractmethod
    def ejecutar(self, panel): ...


class CajaTexto:
    """Adapta tk.Text para que tenga .get() como una StringVar."""

    def __init__(self, widget):
        self.widget = widget

    def get(self):
        return self.widget.get("1.0", "end")


class OpcionFormulario(OpcionMenu):
    """Plantilla: dibuja un formulario y llama a enviar(). Campos: (etiqueta, clave, tipo)."""
    campos, boton = [], "Guardar"

    @abstractmethod
    def enviar(self, v):
        """Recibe dict clave->texto. Devuelve el mensaje de exito o lanza ValueError."""

    def ejecutar(self, panel):
        panel.limpiar()
        panel.titulo(self.texto)
        marco = ttk.Frame(panel.marco)
        marco.pack(anchor="w")
        v = {}
        for fila, (etiqueta, clave, tipo) in enumerate(self.campos):
            ttk.Label(marco, text=etiqueta + ":").grid(row=fila, column=0, sticky="nw", pady=8)
            if tipo == "texto":
                w = tk.Text(marco, width=58, height=12, wrap="word")
                v[clave] = CajaTexto(w)
            else:
                v[clave] = tk.StringVar()
                w = (ttk.Combobox(marco, textvariable=v[clave], values=tipo,
                                  state="readonly", width=39) if tipo else
                     ttk.Entry(marco, textvariable=v[clave], width=42))
            w.grid(row=fila, column=1, padx=12, pady=8)
        ttk.Button(marco, text=self.boton, command=lambda: self._enviar(panel, v)).grid(
            row=len(self.campos), column=1, sticky="w", pady=15)

    def _enviar(self, panel, v):
        try:
            mensaje = self.enviar({k: x.get().strip() for k, x in v.items()})
        except ValueError as error:
            messagebox.showerror("Error", str(error))
            return
        messagebox.showinfo(self.texto, mensaje)
        panel.inicio()


class OpcionTabla(OpcionMenu):
    """Plantilla: muestra una tabla. Columnas: (id, texto, ancho)."""
    titulo, columnas = "", []

    @abstractmethod
    def filas(self): ...

    def ejecutar(self, panel):
        panel.limpiar()
        panel.titulo(self.titulo)
        tabla = ttk.Treeview(panel.marco, columns=[c[0] for c in self.columnas], show="headings")
        for col, texto, ancho in self.columnas:
            tabla.heading(col, text=texto)
            tabla.column(col, width=ancho)
        for fila in self.filas():
            tabla.insert("", "end", values=fila)
        tabla.pack(fill="both", expand=True)


class OpcionRegistrarPaciente(OpcionFormulario):
    id, texto, boton = "registrar_paciente", "Registrar paciente", "Guardar paciente"
    campos = [("DNI (8 dígitos)", "dni", None), ("Nombres", "nombres", None),
              ("Apellidos", "apellidos", None), ("Edad", "edad", None)]

    def __init__(self, servicio: ServicioPacientes):
        self.servicio = servicio

    def enviar(self, v):
        p = self.servicio.registrar(**v)
        return f"Paciente registrado correctamente.\nCódigo: {p.codigo}"


class OpcionActualizarPaciente(OpcionFormulario):
    id, texto, boton = "actualizar_paciente", "Actualizar paciente", "Actualizar"
    campos = [("Código del paciente", "codigo", None), ("Nuevos nombres", "nombres", None),
              ("Nuevos apellidos", "apellidos", None), ("Nueva edad", "edad", None)]

    def __init__(self, servicio: ServicioPacientes):
        self.servicio = servicio

    def enviar(self, v):
        self.servicio.actualizar(**{**v, "codigo": v["codigo"].upper()})
        return "Datos actualizados correctamente."


class OpcionProgramarCita(OpcionFormulario):
    id, texto, boton = "programar_cita", "Programar cita", "Programar cita"

    def __init__(self, servicio: ServicioCitas, catalogo: CatalogoEspecialidades):
        self.servicio = servicio
        self.campos = [("Código del paciente", "paciente_codigo", None),
                       ("Especialidad", "especialidad", catalogo.nombres),
                       ("Fecha (DD/MM/AAAA)", "fecha", None), ("Hora (HH:MM)", "hora", None)]

    def enviar(self, v):
        c = self.servicio.programar(**{**v, "paciente_codigo": v["paciente_codigo"].upper()})
        return f"Cita programada correctamente.\nCódigo: {c.codigo}"


class OpcionCancelarCita(OpcionFormulario):
    id, texto, boton = "cancelar_cita", "Cancelar cita", "Cancelar cita"
    campos = [("Código de la cita", "codigo", None)]

    def __init__(self, servicio: ServicioCitas):
        self.servicio = servicio

    def enviar(self, v):
        if not self.servicio.cancelar(v["codigo"].upper()):
            raise ValueError("No se encontró una cita programada con ese código.")
        return "Cita cancelada correctamente."


class OpcionRegistrarAtencion(OpcionFormulario):
    id, texto, boton = "registrar_atencion", "Registrar atención", "Guardar atención"

    def __init__(self, servicio: ServicioAtenciones, catalogo: CatalogoEspecialidades):
        self.servicio = servicio
        self.campos = [("Código del paciente", "paciente_codigo", None),
                       ("Especialidad", "especialidad", catalogo.nombres),
                       ("Descripción", "descripcion", "texto")]

    def enviar(self, v):
        a = self.servicio.registrar(**{**v, "paciente_codigo": v["paciente_codigo"].upper()})
        return f"Atención registrada correctamente.\nCódigo: {a.codigo}"


class OpcionVerPacientes(OpcionTabla):
    id, texto, titulo = "ver_pacientes", "Ver pacientes", "Pacientes registrados"
    columnas = [("codigo", "Código", 90), ("nombre", "Paciente", 260),
                ("edad", "Edad", 70), ("dni", "DNI", 100)]

    def __init__(self, datos):
        self.datos = datos

    def filas(self):
        return [(p.codigo, f"{p.nombres} {p.apellidos}", p.edad, p.dni_mascara)
                for p in self.datos.pacientes]


class OpcionVerCitas(OpcionTabla):
    id, texto, titulo = "ver_citas", "Consultar citas", "Citas registradas"
    columnas = [("codigo", "Código", 80), ("paciente", "Paciente", 90),
                ("especialidad", "Especialidad", 150), ("fecha", "Fecha", 100),
                ("hora", "Hora", 70), ("estado", "Estado", 100)]

    def __init__(self, datos):
        self.datos = datos

    def filas(self):
        return [(c.codigo, c.paciente_codigo, c.especialidad, c.fecha, c.hora, c.estado)
                for c in self.datos.citas]


class OpcionReporte(OpcionMenu):
    id = "reporte"

    def __init__(self, reporte: Reporte, datos):
        self.reporte, self.datos, self.texto = reporte, datos, reporte.titulo

    def ejecutar(self, panel):
        r = self.reporte.generar(self.datos)
        panel.limpiar()
        panel.titulo(self.texto)
        fecha = lambda s: datetime.strptime(s, "%Y-%m-%d").strftime("%d/%m/%Y")
        for nombre, valor in (("Periodo", f"{fecha(r['desde'])} al {fecha(r['hasta'])}"),
                              ("Total de atenciones", r["total_atenciones"]),
                              ("Pacientes atendidos", r["pacientes_atendidos"])):
            fila = ttk.Frame(panel.marco)
            fila.pack(anchor="w", fill="x", pady=10)
            ttk.Label(fila, text=nombre + ":", font=(FUENTE, 12, "bold")).pack(side="left")
            ttk.Label(fila, text=str(valor), font=(FUENTE, 12)).pack(side="left", padx=10)


class OpcionReiniciar(OpcionMenu):
    id, texto, separada = "reiniciar", "Reiniciar datos", True

    def __init__(self, servicio: ServicioMantenimiento):
        self.servicio = servicio

    def ejecutar(self, panel):
        if messagebox.askyesno("Reiniciar datos",
                               "¿Está seguro de que desea eliminar TODOS los pacientes, "
                               "citas y atenciones?\n\nEsta acción no se puede deshacer."):
            self.servicio.reiniciar()
            messagebox.showinfo("Datos reiniciados", "Todos los datos fueron eliminados "
                                "correctamente.\nPacientes: 0\nCitas: 0\nAtenciones: 0")
            panel.inicio()


class PantallaLogin:
    def __init__(self, root, autenticador: Autenticador, al_ingresar):
        self.autenticador, self.al_ingresar = autenticador, al_ingresar
        root.geometry("520x420")
        cont = ttk.Frame(root, padding=35)
        cont.pack(expand=True)
        ttk.Label(cont, text="CENTRO DE SALUD", font=(FUENTE, 22, "bold")).pack(pady=(0, 5))
        ttk.Label(cont, text="Villa del Norte", font=(FUENTE, 15)).pack(pady=(0, 25))
        form = ttk.Frame(cont)
        form.pack()
        self.usuario, self.clave = tk.StringVar(), tk.StringVar()
        for fila, (etiqueta, var, mostrar) in enumerate(
                (("Usuario:", self.usuario, ""), ("Contraseña:", self.clave, "*"))):
            ttk.Label(form, text=etiqueta).grid(row=fila, column=0, sticky="w", pady=8)
            ttk.Entry(form, textvariable=var, show=mostrar, width=30).grid(
                row=fila, column=1, padx=10, pady=8)
        ttk.Button(cont, text="Iniciar sesión", command=self.iniciar).pack(
            pady=20, ipadx=15, ipady=5)
        ttk.Label(cont, text="Demo: admin / recepcion / doctor", foreground="gray").pack()

    def iniciar(self):
        rol = self.autenticador.autenticar(self.usuario.get(), self.clave.get())
        if rol:
            self.al_ingresar(rol)
        else:
            messagebox.showerror("Inicio de sesión", "Usuario o contraseña incorrectos.")


class PantallaMenu:
    def __init__(self, root, rol: Rol, opciones, datos, al_cerrar_sesion):
        root.geometry("1050x680")
        encabezado = ttk.Frame(root, padding=15)
        encabezado.pack(fill="x")
        ttk.Label(encabezado, text="CENTRO DE SALUD VILLA DEL NORTE",
                  font=(FUENTE, 20, "bold")).pack(side="left")
        ttk.Label(encabezado, text=f"Rol: {rol.nombre}", font=(FUENTE, 11)).pack(side="right")
        ttk.Separator(root).pack(fill="x", padx=15)
        principal = ttk.Frame(root, padding=20)
        principal.pack(fill="both", expand=True)
        izquierda = ttk.Frame(principal)
        izquierda.pack(side="left", fill="y", padx=(0, 20))
        marco = ttk.Frame(principal)
        marco.pack(side="right", fill="both", expand=True)
        panel = PanelContenido(marco, datos)
        for opcion in opciones:
            if rol.puede(opcion):
                ttk.Button(izquierda, text=opcion.texto, width=25,
                           command=lambda o=opcion: o.ejecutar(panel)).pack(
                    fill="x", pady=(18, 4) if opcion.separada else 4)
        ttk.Button(izquierda, text="Cerrar sesión", width=25,
                   command=al_cerrar_sesion).pack(fill="x", pady=(8, 4))
        panel.inicio()


class AplicacionSalud:
    """Solo navega entre pantallas."""

    def __init__(self, root, autenticador, opciones, datos):
        self.root, self.autenticador = root, autenticador
        self.opciones, self.datos = opciones, datos
        root.title("Centro de Salud Villa del Norte")
        root.minsize(900, 600)
        try:
            ttk.Style().theme_use("clam")
        except tk.TclError:
            pass
        self.mostrar_login()

    def _limpiar(self):
        for w in self.root.winfo_children():
            w.destroy()

    def mostrar_login(self):
        self._limpiar()
        PantallaLogin(self.root, self.autenticador, self.mostrar_menu)

    def mostrar_menu(self, rol):
        self._limpiar()
        PantallaMenu(self.root, rol, self.opciones, self.datos, self.mostrar_login)


# ============ 8. RAIZ DE COMPOSICION (DIP: unico lugar con clases concretas) ============
def construir_aplicacion(root):
    datos = DatosCentro()
    repositorio = RepositorioJSON()
    exportador = ExportadorTXT(ARCHIVO.parent)
    persistencia = GestorPersistencia(repositorio, [exportador])
    if repositorio.cargar(datos):
        persistencia.exportar(datos)

    generador, catalogo = GeneradorCodigo(), CatalogoEspecialidades(ESPECIALIDADES)
    pacientes = ServicioPacientes(
        datos, persistencia, HasheadorHMAC(), EnmascaradorDNI(), generador,
        [ValidadorDNI(), ValidadorNombres(), ValidadorEdad()],
        [ValidadorNombres(), ValidadorEdad()])
    citas = ServicioCitas(datos, persistencia, generador, catalogo, ValidadorFechaHora())
    atenciones = ServicioAtenciones(datos, persistencia, generador, catalogo)
    mantenimiento = ServicioMantenimiento(datos, repositorio, [exportador])

    opciones = [  # OCP: para agregar una opcion basta anadirla aqui
        OpcionRegistrarPaciente(pacientes), OpcionActualizarPaciente(pacientes),
        OpcionVerPacientes(datos), OpcionProgramarCita(citas, catalogo),
        OpcionVerCitas(datos), OpcionCancelarCita(citas),
        OpcionRegistrarAtencion(atenciones, catalogo),
        OpcionReporte(ReporteSemanal(), datos), OpcionReiniciar(mantenimiento)]
    autenticador = AutenticadorEnMemoria({
        "admin": ("admin123", Administrador()),
        "recepcion": ("recep123", Recepcionista()),
        "doctor": ("doctor123", Medico())})
    return AplicacionSalud(root, autenticador, opciones, datos)


def main():
    root = tk.Tk()
    construir_aplicacion(root)
    root.mainloop()


if __name__ == "__main__":
    main()
