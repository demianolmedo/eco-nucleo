/**
 * TODOS los textos de la interfaz (DISENO, sección 7). Ningún componente escribe un texto suelto.
 * `{app}` se reemplaza por NOMBRE_APP (src/marca.ts); `{n}`, `{agente}`, etc. por los valores que se pasen a `t()`.
 * El bloque `extra` lleva los textos que DISENO 7 no traía, aprobados por el dueño el 27-nov-2026.
 */
import { NOMBRE_APP } from "../marca";

export const es = {
  // 7.1 Marco
  marco: {
    secciones: {
      equipo: "Equipo",
      cuentas: "Cuentas",
      capacidades: "Capacidades",
      conversaciones: "Conversaciones",
      aprobaciones: "Aprobaciones",
      tareas: "Tareas",
      memoria: "Memoria",
      actividad: "Actividad",
      ajustes: "Ajustes",
    },
    salud: {
      ok: "Todo en orden",
      detenido: "{n} agente detenido",
      sinMotor: "Sin conexión con el motor",
      actualizando: "Actualizando",
    },
    diagnostico: "Revisar todo",
    modo: { claro: "Claro", oscuro: "Oscuro", sistema: "Como el sistema" },
  },

  // 7.2 Asistente (titulares, apoyos y acciones de la tabla 4.1, más los extra)
  asistente: {
    pasos: [
      { titular: "Tu equipo de agentes, en tu computadora", apoyo: "Lo armas en unos minutos. Todo queda en tu equipo.", accion: "Empezar" },
      { titular: "¿Quién les va a escribir?", apoyo: "Así elegimos el tipo de cuenta correcto.", accion: "Continuar" },
      { titular: "Elige el motor de tu equipo", apoyo: "Usa tu propio plan. Lo pagas tú al proveedor.", accion: "Continuar" },
      { titular: "Instalando el motor", apoyo: "Es el instalador oficial. Verificamos su firma.", accion: "" },
      { titular: "Inicia sesión con tu cuenta", apoyo: "Se abre la página del proveedor. Nunca vemos tu contraseña.", accion: "Abrir navegador" },
      { titular: "Arma tu equipo", apoyo: "Empieza con una plantilla. Después cambias todo.", accion: "Continuar" },
      { titular: "Dale un bot a cada agente", apoyo: "Así les escribes desde el celular. Es opcional.", accion: "Conectar" },
      { titular: "Esto se va a instalar", apoyo: "Puedes deshacerlo cuando quieras.", accion: "Instalar equipo" },
      { titular: "Tu equipo está listo", apoyo: "Escríbele al coordinador para empezar.", accion: "Ver mi equipo" },
    ],
    usarClave: "Usar una clave",
    avance: "Paso {n} de 9",
    paso2: { soloYo: "Solo yo", equipo: "También mi equipo", nota: "Para varias personas, cada proveedor pide clave o plan de empresa." },
    paso3: { instalado: "Instalado", sinInstalar: "Sin instalar", antigua: "Versión antigua", enlace: "Qué permite cada proveedor" },
    paso4: { descargando: "Descargando", firma: "Verificando la firma", listo: "Listo" },
    paso5: { espera: "Te esperamos. Vuelve cuando termines.", pegaClave: "Pega tu clave", guardarClave: "Guardar clave", dondeClave: "La guardamos solo en tu equipo." },
    paso6: {
      unAsistente: "Un asistente", equipoChico: "Equipo chico", deCero: "Empiezo de cero",
      nombre: "Nombre", queHace: "Qué hace", agregar: "Agregar agente", gasto: "Más agentes trabajando gastan más de tu plan.",
    },
    paso7: {
      botfather: "Abre BotFather y crea un bot", abrirTelegram: "Abrir Telegram", pegaLlave: "Pega aquí la llave del bot",
      escribile: "Escríbele hola a tu bot", encontrado: "Te encontramos: {nombre}. ¿Eres tú?", siSoyYo: "Sí, soy yo", noSoyYo: "No soy yo", ahoraNo: "Ahora no",
    },
    paso8: { carpeta: "Una carpeta en {ruta}", agentes: "{n} agentes", bots: "{n} bots de Telegram", agente: "1 agente", bot: "1 bot de Telegram", arranque: "Se abre solo al encender", verDetalle: "Ver detalle" },
    paso9: { nota: "Tu equipo trabaja mientras esta computadora esté encendida." },
    // fase 11b (DISENO 4.1, "Plantillas por rubro")
    rubro: {
      porRubro: "Por rubro", otroRubro: "Otro rubro", saltar: "Saltar preguntas", tareasTitulo: "Sus primeras tareas",
      meta: "{agente} · {cuando}", tuNegocio: "tu negocio", tareasProgramadas: "{n} tareas programadas", tareaProgramada: "1 tarea programada", errorCarga: "No pudimos cargar las plantillas",
      momentos: {
        elegir: { titular: "Elige el rubro de tu negocio", apoyo: "Trae un equipo armado. Después cambias todo.", accion: "Continuar" },
        preguntas: { titular: "Cuéntanos lo básico de tu negocio", apoyo: "Con esto tu equipo arranca sabiendo quién eres.", accion: "Continuar" },
        equipo: { titular: "Tu equipo y sus primeras tareas", apoyo: "Apaga las que no quieras. Cada tarea usa tu plan.", accion: "Continuar" },
      },
      cuando: { todos: "Todos los días", lunesAViernes: "Lunes a viernes", cada: "Cada {dia}", diaMes: "El día {n} de cada mes", hora: "{cuando}, {hora}" },
    },
    // fase 11b (DISENO 4.1, "Recorrido de prueba")
    recorrido: {
      ver: "Ver demostración", verApoyo: "Dos minutos. Sin cuenta y sin gastar nada.", marca: "Demostración con datos inventados",
      saltar: "Saltar", pausa: "Pausa", seguir: "Seguir", aprobar: "Aprobar", armar: "Armar el mío", verDeNuevo: "Ver de nuevo",
      siguiente: "Siguiente", anterior: "Anterior", escena: "Escena {n} de 6", empresa: "Comercio de muestra", cliente: "Cliente de muestra",
      tarjeta: "Enviar la cotización al cliente",
      cierre: { titular: "Así trabaja un equipo de agentes", apoyo: "El tuyo lo armas con tu negocio y tus reglas." },
      leyendas: ["Este es un equipo de muestra.", "Un cliente pide una cotización.", "El coordinador reparte el trabajo.",
        "Ventas consulta la memoria de la empresa.", "Lo importante lo apruebas tú.", "La respuesta sale armada."],
    },
    retomar: "Seguimos donde quedaste.",
    salir: { pregunta: "¿Salir del asistente? Puedes seguir después.", salir: "Salir", seguir: "Seguir aquí" },
    atras: "Atrás",
  },

  // 7.3 Equipo y ficha
  equipo: {
    vistas: { mapa: "Mapa", lista: "Lista" },
    acciones: { agente: "Agente", buscar: "Buscar" },
    estados: {
      trabajando: "Trabajando", esperando: "Esperando", pidePermiso: "Pide permiso", dormido: "Dormido",
      pausa: "En pausa", sinCupo: "Sin cupo", detenido: "Detenido",
      // ecosistema isla y app, fase 1: a pedido (NexOS)
      listo: "Listo", sinConexion: "Sin conexión",
    },
    // a pedido, el encabezado cuenta estados: "6 agentes: 1 esperando tu OK, 2 listos, 1 trabajando". Lo que necesita al dueño, primero.
    resumen: {
      agentes: "{n} agentes", agente: "1 agente", pidePermiso: "{n} esperando tu OK", sinConexion: "{n} sin conexión",
      trabajando: "{n} trabajando", esperando: "{n} con mensajes", listos: "{n} listos", listo: "1 listo", pausa: "{n} en pausa",
    },
    despiertos: "{n} de {max} despiertos",
    seDespierta: "Se despierta solo cuando le escriben",
    mas: "{n} más",
    rotulo: { canal: "{canal}", herramientas: "{n} herramientas", sinCanal: "Sin canal" },
    lineas: {
      mensajes: "{n} mensajes hoy", ultimo: "Último: {asunto}", cerebro: "Cerebro de la empresa",
      buscando: "{agente} está buscando", anoto: "{agente} anotó algo",
    },
    esperandoRespuesta: "Esperando tu respuesta",
    vacio: { titulo: "Todavía no hay agentes", accion: "Crear el primero" },
    pestanas: { identidad: "Identidad", rol: "Rol", memoria: "Memoria", herramientas: "Herramientas", permisos: "Permisos", canal: "Canal" },
    pestanaCapacidades: "Capacidades",   // C2: con isla (NexOS), la pestaña Herramientas pasa a llamarse así y suma lo de la isla
    menu: { editar: "Editar", pausar: "Pausar", reanudar: "Reanudar", duplicar: "Duplicar", reiniciar: "Reiniciar", quitar: "Quitar" },
    crear: { nuevo: "Agente nuevo", borrador: "Borrador", crear: "Crear agente", propuestaDe: "Propuesta de {agente}", copiaDe: "Copia de {nombre}" },
    deshacer: { listo: "Listo.", deshacer: "Deshacer", recuperar: "Recuperar" },
    pausar: { pregunta: "¿Pausar a {nombre}? No va a recibir mensajes ni tareas.", si: "Pausar", no: "Cancelar" },
    pie: { sinCambios: "Sin cambios", cambio: "1 cambio sin guardar", cambios: "{n} cambios sin guardar", descartar: "Descartar", guardar: "Guardar" },
    confirmar: { titulo: "Esto va a cambiar", aplicar: "Aplicar cambios", cancelar: "Cancelar", aplicados: "Cambios aplicados" },
    identidad: {
      foto: "Foto", cambiarFoto: "Cambiar foto", nombre: "Nombre", tono: "Tono", cercano: "Cercano", formal: "Formal",
      directo: "Directo", otro: "Otro", presenta: "Cómo se presenta", saluda: "Así saluda",
    },
    rol: {
      tipo: "Tipo", coordinador: "Coordinador", area: "Área", revisor: "Revisor", queHace: "Qué hace", reglas: "Sus reglas",
      agregarRegla: "Agregar regla", capacidad: "Capacidad", alta: "Alta", media: "Media", rapida: "Rápida",
    },
    memoria: {
      queSabe: "Qué sabe y de dónde lo saca", siempre: "Siempre presente", suyas: "Sus memorias", cerebro: "Cerebro de la empresa",
      enQueQuedo: "En qué quedó", consulto: "Lo que consultó", lineas: "{n} de 200 líneas", fuente: "Fuente", ver: "Ver", editar: "Editar",
      olvidar: "Olvidar", deshacerCambio: "Deshacer un cambio", reemplazada: "Reemplazada", vacia: "Este agente todavía no anotó nada",
    },
    origen: { anoto: "Lo anotó {agente} el {fecha}", conversacion: "Desde una conversación", archivo: "Desde un archivo", nombra: "Nombra a" },
    olvidar: { pregunta: "¿Olvidar esta nota? Puedes recuperarla durante 30 días.", si: "Olvidar", no: "Cancelar" },
    herramientas: {
      basicas: "Básicas", trabajo: "Trabajo", datos: "Datos de la empresa", soloLectura: "Solo lectura", buscar: "Buscar herramienta",
      noDisponible: "No disponible todavía", conectar: "Conectar cuenta", leera: "Va a poder leer: {que}", pidePermiso: "Para enviar o cambiar, te pide permiso",
      deTrabajo: { calendar: "Google Calendar", sheets: "Google Sheets", gmail: "Gmail", outlook: "Outlook", excel: "Excel" },
      motivos: { gmail: "Google pide una auditoría paga", outlook: "Necesita un administrador de empresa", excel: "Todavía no hay conector oficial" },
      propias: {
        carpeta: "Su carpeta", internet: "Buscar en internet", memoria: "Memoria de la empresa", agentes: "Hablar con otros agentes",
        tareas: "Tareas programadas", base: "Base de datos",
      },
    },
    permisos: {
      nivel: "Nivel", soloLee: "Solo lee", leePide: "Lee y pide permiso para cambiar", libre: "Trabaja libre en su carpeta",
      extra: "Permisos extra", sinExtra: "Sin permisos extra", quitar: "Quitar permiso",
    },
    canal: {
      telegram: "Telegram", conectado: "Conectado", sinConectar: "Sin conectar", quien: "Quién puede escribirle", agregar: "Agregar persona",
      probar: "Probar", oficial: "Canal oficial", puente: "Puente propio", sinCanal: "Este agente no tiene canal", conectar: "Conectar Telegram",
    },
    quitar: { pregunta: "¿Quitar a {nombre}? Puedes recuperarlo durante 30 días.", si: "Quitar", no: "Cancelar" },
  },

  // 7.4 Aprobaciones
  aprobaciones: {
    filtros: {
      pendientes: "Pendientes", aprobadas: "Aprobadas", rechazadas: "Rechazadas", permisos: "Permisos", propuestas: "Propuestas",
      agente: "Agente", fecha: "Fecha", limpiar: "Limpiar filtros",
    },
    propuestas: {
      agente: "Propuesta de agente", habilidad: "Propuesta de habilidad", revisar: "Revisar", crear: "Crear agente", aprobar: "Aprobar",
      proponeAgente: "{agente} propone un agente nuevo: {nombre}", quiereAprender: "{agente} quiere aprender: {habilidad}",
    },
    columnas: { pedido: "Pedido", agente: "Agente", quiere: "Quiere", cuando: "Cuándo" },
    botones: { unaVez: "Una vez", siempre: "Siempre", no: "No", verDetalle: "Ver detalle" },
    siempre: { texto: "{agente} podrá hacerlo sin preguntar.", si: "Permitir siempre", no: "Cancelar" },
    lote: { seleccionados: "{n} seleccionados", rechazar: "Rechazar seleccionados" },
    vacio: "Nada espera tu aprobación",
    vacioFiltro: "No hay pedidos con este filtro.",
    error: "No pudimos cargar los pedidos.",
    avisoSistema: "{agente} pide permiso",
  },

  // 7.5 Tareas
  tareas: {
    filtros: { enCurso: "En curso", enEspera: "En espera", hechas: "Hechas", fijas: "Fijas" },
    columnas: { tarea: "Tarea", agente: "Agente", estado: "Estado", desde: "Desde" },
    menu: { ver: "Ver", parar: "Parar", reanudar: "Reanudar", reasignar: "Reasignar" },
    nueva: {
      boton: "Tarea", que: "Qué hay que hacer", quien: "Quién", cuando: "Cuándo", ahora: "Ahora", repetir: "Repetir",
      cadaDia: "Cada día", cadaSemana: "Cada semana", crear: "Crear tarea",
    },
    vacio: { titulo: "Todavía no hay tareas", accion: "Crear una" },
  },

  // 7.6 Memoria, Actividad y Ajustes
  memoria: {
    pestanas: { empresa: "De la empresa", agente: "Por agente", personas: "Personas y empresas" },
    columnas: { carpeta: "Carpeta", tema: "Tema", quien: "Quién", origen: "De dónde vino" },
    agregar: "Agregar",
    obsidian: "Abrir en Obsidian",
    carpetas: { porOrdenar: "Por ordenar", proyectos: "Proyectos", areas: "Áreas", recursos: "Recursos", archivo: "Archivo", diario: "Diario" },
    busqueda: {
      palabras: "Búsqueda por palabras", significado: "Buscar por significado", activar: "Activar",
      instala: "Instala un buscador local en tu equipo. Ocupa {tamano}.", soloPalabras: "Ahora buscamos solo por palabras", conversacion: "Conversación",
    },
    agregarNota: { soltar: "Suelta un archivo o pega un texto", ordena: "Un agente lo va a ordenar" },
    // "Agregar la primera nota" quedó acortado para el tope de 3 palabras (decisión del dueño al aceptar la maqueta).
    vacio: { titulo: "El cerebro todavía está vacío", accion: "Agregar la primera" },
  },
  actividad: {
    columnas: { hora: "Hora", de: "De", para: "Para", resumen: "Resumen" },
    tipos: { mensaje: "Mensaje", accion: "Acción", aviso: "Aviso", cambioCuenta: "Cambio de cuenta" },
    nuevas: "{n} nuevas",
  },
  ajustes: {
    secciones: {
      general: "General", papelera: "Papelera", motores: "Motores", equipo: "Equipo", actualizaciones: "Actualizaciones",
      diagnostico: "Diagnóstico", quitar: "Quitar",
    },
    despiertos: {
      titulo: "Agentes trabajando a la vez", sugerido: "Sugerido para esta computadora: {n}",
      nota: "Más a la vez gastan más memoria y más de tu plan.",
    },
    acciones: {
      cambiarCuenta: "Cambiar cuenta", exportar: "Exportar equipo", importar: "Importar equipo", buscarAhora: "Buscar ahora",
      guardarInforme: "Guardar informe", quitarApp: "Quitar {app}",
    },
    quitarApp: "La carpeta de tu equipo se conserva en {ruta}.",
  },

  // 7.6b Cuentas y modelos
  // Capacidades, fase C1 (NexOS): solo lectura, lo que informa la isla más las herramientas de fábrica
  capacidades: {
    explica: "Lo que tus agentes pueden usar, por programa: la app, su skill y su conector. Lo que no es de un programa va en Generales.",
    soloIsla: "Instalar, prender y apagar se confirma en la isla.",
    buscar: "Buscar capacidad", vacio: "No hay capacidades con estos filtros",
    sinDatos: { titulo: "Sin datos de la isla", texto: "Se muestran solo las herramientas de fábrica. La lista vuelve sola cuando la isla esté funcionando." },
    version: { titulo: "La isla es más nueva que esta lista", texto: "Se muestran solo las herramientas de fábrica hasta que se actualice esta parte.", nucleo: "Del núcleo", sinDato: "Sin dato" },
    descartadas: "{n} capacidades de la isla no se muestran porque no se pudieron leer.",
    descartadaUna: "Una capacidad de la isla no se muestra porque no se pudo leer.",
    columnas: { capacidad: "Capacidad", tipo: "Tipo", nivel: "De quién es", estado: "Estado", usan: "La usan", version: "Versión" },
    tipos: { skill: "Skill", conector: "Conector", app: "App", fabrica: "De fábrica" },
    niveles: { nexos: "De NexOS", fabricante: "Del fabricante", revisado: "Revisada por NexOS", sin_revisar: "Sin revisar", persona: "Tuya", otro_programa: "De otro programa", sistema: "Viene con el sistema" },
    estados: { disponible: "Disponible", prendida: "Prendida", apagada: "Apagada", con_problemas: "Con problemas" },
    marcas: { actualizacion: "Hay versión {v}", pideOk: "Pide tu OK", noOfrecer: "No se ofrece", volverOfrecer: "Volver a ofrecer", vuelveOfrecer: "{capacidad}: Nexo la puede volver a proponer.", fija: "Viene con NexOS", soloSeMuestra: "Solo se muestra" },
    avisos: { usa_comandos: "Usa comandos", nombra_direcciones: "Nombra sitios de internet" },
    usan: { apagada: "Nadie (apagada)", todos: "Todos", nadie: "Nadie todavía", uno: "Solo {agente}", varios: "{n} agentes", enFicha: "Se cambia en la ficha de cada agente" },
    // C2/C4: a quién se le da cada una (solo el dueño, con su llave; vale desde el próximo turno de cada agente)
    dar: {
      accion: "Dar a…", titulo: "Quién usa {capacidad}", todos: "Todos, también los nuevos",
      cubreTodos: "La tienen todos. ¿Que la reciban también los agentes nuevos?",
      explica: "Los cambios se aplican juntos y se confirman en la isla. Quitarla vale desde el próximo turno de ese agente.",
      regla: { conector: "Un conector nace solo para el coordinador: dáselo a quien lo necesite.", resto: "De fábrica la usan todos los agentes." },
      columnas: { agente: "Agente", tiene: "La tiene" }, filtro: { si: "La tiene", no: "No la tiene" },
      buscar: "Buscar agente", vacio: "No hay agentes con estos filtros",
      quitar: { pregunta: "¿Quitarle {capacidad} a {agente}? Desde su próximo turno ya no la tiene.", si: "Quitar", no: "Cancelar" },
      dada: "{capacidad}: ahora la tiene {agente}.", quitada: "{capacidad}: {agente} ya no la tiene.", paraTodos: "{capacidad}: ahora la usan todos.",
      unCambio: "Un cambio sin aplicar", cambios: "{n} cambios sin aplicar", descartar: "Descartar", aplicarUno: "Aplicar el cambio", aplicar: "Aplicar {n} cambios",
      aplicados: "Listo: se aplicaron {n} cambios.", cancelado: "Cancelado: no se cambió nada.",
    },
    ficha: {
      fabrica: "De fábrica", isla: "Skills, conectores y apps",
      explica: "Lo que este agente puede usar de lo instalado en la isla. Los cambios se aplican juntos, se confirman en la isla y valen desde su próximo turno.",
      nuevo: "Se eligen después de crear el agente.", sinIsla: "Sin datos de la isla: por ahora solo se ven las de fábrica.",
      vacio: "No hay capacidades con estos filtros",
    },
    peso: "{n} MB",
    // por programa: un renglón por programa, con lo que tiene y lo que puede tener
    programas: {
      titulo: "Programas", buscar: "Buscar programa", vacio: "No hay programas con estos filtros",
      columnas: { programa: "Programa", tiene: "Tiene", hacer: "Qué pueden hacer", estado: "Estado" },
      ver: "Ver", verDe: "Ver {programa}",
      filtros: { tipos: "Tipo", extra: "Skill o conector", puedeSumar: "Puede sumar algo", origen: "De dónde" },
      extra: { si: "Con skill o conector", no: "Solo la app" },
      puedeSumar: { si: "Puede sumar algo", no: "Nada para sumar" },
      origen: { sistema: "Del sistema", catalogo: "Del catálogo de NexOS", nucleo: "Del núcleo", por_fuera: "Agregada por fuera" },
      suma: "Puede sumar: {que}",
      corto: {
        comprobado: "Por la pantalla", sin_probar: "Abrirlo; la pantalla, sin probar", no_anda: "Abrirlo; la pantalla no anda",
        skill: "Por detrás, con su skill", conector: "En vivo, con su conector", nada: "Nada conocido",
      },
    },
    // fase I1: lo agregado por fuera; una skill de afuera pide el OK del dueño antes de que la use alguien
    revisar: {
      nueva: "Pide tu OK", cambio: "Cambió: pide tu OK", sin_huella: "Sin huella: no se puede aceptar",
      sinHuella: "Es muy grande o no se pudo leer: no hay forma de saber si cambia, así que ningún agente la usa.", porFuera: "Agregada por fuera", quitaFuera: "Se quita desde donde la instalaste",
      nadie: "Nadie, hasta que la aceptes", aceptar: "Aceptar", aceptarDe: "Aceptar {capacidad}",
      pregunta: "¿Aceptar {capacidad}? No vino de NexOS: son instrucciones que tus agentes van a seguir. Desde su próximo turno la usan todos.",
      preguntaCambio: "¿Aceptar los cambios de {capacidad}? La skill cambió desde que la aceptaste. Desde su próximo turno la usan todos otra vez.",
      si: "Aceptar", no: "Cancelar",
      aceptada: "{capacidad}: aceptada. Los agentes la usan desde su próximo turno.",
      ficha: "Pide tu OK en Capacidades",
    },
    // fase C3: instalar, quitar, prender y apagar desde Agentes (se confirma en la isla; lo hace el sistema)
    instalar: {
      titulo: "Instalar {capacidad}", explica: "Se confirma en la isla y lo instala el sistema. Puedes seguir usando la app mientras tanto.",
      que: "Qué es", usan: "Lo van a usar", comoViene: "Como viene de fábrica: {regla}", algunos: "Solo algunos agentes",
      fabrica: { todos: "todos los agentes", conector: "solo Nexo", mixto: "la app y la skill, todos; el conector, solo Nexo" },
      version: "versión {v}", peso: "Pesa {bajar} MB para bajar y {disco} MB en el disco.",
      casa: { nada: "No entra a tus carpetas", solo_lectura: "Lee tus carpetas, sin cambiar nada", completa: "Lee y cambia tus carpetas" },
      red: { ninguna: "Sin internet", local: "Solo la red de esta computadora", internet: "Usa internet" },
      escribe: "Escribe en: {carpetas}", herramientas: "Puede: {lista}",
      cancelar: "Cancelar", pedir: "Pedir en la isla",
      quitar: "Quitar", quitarDe: "Quitar {capacidad}", quitarPrograma: "Quitar el programa", prender: "Prender", apagar: "Apagar",
      listo: { instalar: "{capacidad}: instalado.", quitar: "{capacidad}: quitado.", prender: "{capacidad}: prendido.", apagar: "{capacidad}: apagado." },
      fallo: "{capacidad}: no se pudo. {motivo}",
      avance: { en_cola: "En cola", bajando: "Bajando…", armando: "Armando…", aplicando: "Aplicando…" },
      // permiso por herramienta de un conector (se confirma en la isla)
      permiso: { titulo: "Herramientas", explica: "Elige cuándo te pregunta antes de usar cada una.", importante: "importante",
        niveles: { importante: "Lo importante", siempre: "Siempre", apagada: "Apagada" }, listo: "{herramienta}: {nivel}.", de: "Permiso de {herramienta}" },
    },
    generales: { titulo: "Generales", explica: "Skills y conectores que no son de un programa, y las herramientas de fábrica.", buscar: "Buscar capacidad" },
    paraInstalar: { titulo: "Para instalar", explica: "Lo que ofrece el catálogo de NexOS y todavía no está instalado.", buscar: "Buscar en el catálogo", vacio: "No hay nada para instalar con estos filtros", trae: "Qué trae" },
    programa: {
      hacer: "Qué pueden hacer los agentes", tiene: "Tiene", puedeTener: "Puede tener",
      nadaMas: "No hay nada más para sumar en el catálogo.",
      nadaConocido: "Nada conocido: el catálogo no tiene skill ni conector para este programa.",
      usan: "La usan: {quien}",
      formas: {
        comprobado: "Abrirlo y manejarlo por la pantalla, con el control de apps. Comprobado.",
        sin_probar: "Se puede abrir; manejarlo por la pantalla, sin probar.",
        no_anda: "Se puede abrir; por la pantalla no se pudo manejar.",
        sin_instalar: "La app no está instalada.",
        app_apagada: "La app está apagada en la isla.",
        app_con_problemas: "La app tiene problemas en la isla.",
        controlApagado: "El control de apps está apagado.",
        skill: { prendida: "Hacerlo por detrás, con su skill.", apagada: "Tiene skill, pero está apagada.", con_problemas: "Su skill tiene problemas.", disponible: "Hay una skill para instalar." },
        conector: { prendida: "Manejarlo en vivo, con su conector.", apagada: "Tiene conector, pero está apagado.", con_problemas: "Su conector tiene problemas.", disponible: "Hay un conector para instalar." },
        fabrica: { prendida: "Viene con el núcleo: la usan los agentes que la tengan en su ficha.", apagada: "Está apagada en el núcleo.", con_problemas: "Tiene problemas.", disponible: "Disponible." },
      },
      instalar: "Instalar", instalarDe: "Instalar {capacidad}",
      enLaIsla: "{capacidad}: te abrimos la tarjeta en la isla. Se instala cuando digas que sí ahí.",
      instalarError: "No se pudo pedir la instalación. Revisa que la isla esté funcionando.",
    },
  },

  // el historial completo de lo que se le pidió a cada agente ("Ver todo" de la isla)
  conversaciones: {
    explica: "Todo lo que les pediste a tus agentes, por la isla, Telegram, la app o la voz, también lo que falló o quedó esperando.",
    buscar: "Buscar en lo que pediste", vacio: "No hay conversaciones con estos filtros", sinTexto: "(sin texto)",
    columnas: { pedido: "Lo que pediste", agente: "Agente", canal: "Por dónde", estado: "Cómo terminó", cuando: "Cuándo" },
    canales: { isla: "Isla", telegram: "Telegram", app: "App", voz: "Voz", terminal: "Terminal", agente: "Entre agentes", otro: "Otro" },
    estados: { hecho: "Respondida", fallo: "Falló", pide_permiso: "Pidió permiso", ahora_no: "Ahora no", cancelado: "Cancelada" },
    titulo: "Conversación con {agente}", cargando: "Conversación", noSePudo: "No pudimos abrir esta conversación.",
    pidio: "Lo que pediste", respondio: "La respuesta", historia: "Cómo siguió",
    motor: "con {motor}", directo: "sin motor (directo)",
    sinRespuesta: { hecho: "Sin texto.", fallo: "No se pudo.", pide_permiso: "Está esperando tu permiso.", ahora_no: "Le dijiste \"Ahora no\".", cancelado: "Se canceló." },
  },

  // conciencia de la máquina: lo que Nexo sabe del equipo (pestaña de la ficha del coordinador, solo con la isla)
  maquina: {
    pestana: "Este equipo",
    explica: "Nexo anota lo que pasa en este equipo para entender mejor lo que le pides: qué apps usas, qué se instala, los errores, la red, los USB y las descargas. No sale del equipo.",
    mira: "Nexo mira el equipo", miraSi: "Anotando", miraNo: "Apagado: no anota nada nuevo",
    nombres: "Nombres de archivos", nombresSi: "Al motor le llegan los nombres de lo que bajas", nombresNo: "Al motor le llega solo cuántos archivos llegaron",
    nombresListo: "Listo: cambió lo que le llega al motor", alMotor: "Lo que le llega al motor",
    ocupa: "{dias} días anotados · {mb} MB", nada: "Todavía no anotó nada",
    pendientes: "Lo que sigue pasando", veces: "{n} veces", desde: "desde {cuando}",
    bitacora: "Lo que anotó", buscar: "Buscar", vacio: "No hay nada anotado con estos filtros", vacioTodo: "Todavía no anotó nada en este equipo",
    columnas: { que: "Qué pasó", tema: "Tema", grav: "Importancia", cuando: "Cuándo" },
    temas: { apps: "Apps", instalaciones: "Instalaciones", errores: "Errores", red: "Red", usb: "USB", descargas: "Descargas", equipo: "El equipo" },
    grav: { info: "Dato", novedad: "Novedad", aviso: "Aviso" },
    repetido: "{n} veces seguidas",
    borrar: "Borrar lo anotado", borrarTodo: "Borrar todo",
    queda: "Borra también lo que Nexo te contestó con eso. Los diarios del cerebro se borran aparte, y lo que ya te contestó un motor de la nube queda en la conversación de ese motor.",
    confirmarTodo: "¿Borrar todo lo que Nexo anotó de este equipo? No se puede deshacer.",
    borrado: "Listo: se borró lo anotado", fallo: "No se pudo: {motivo}", cancelado: "Se canceló en la isla",
    prendido: "Nexo vuelve a mirar el equipo", apagado: "Nexo dejó de mirar el equipo",
    noSePudo: "No pudimos leer lo que sabe Nexo del equipo.",
  },

  // fase C3: lo que se aprueba se confirma en la isla (la app no aprueba nada sola)
  isla: { titulo: "Confírmalo en la isla", cancelar: "Cancelar", mas: "y {n} cambios más", enCurso: "Lo está haciendo el sistema" },

  // NexOS: motores a pedido y login sin terminal (todo se confirma en la isla)
  sesionPanel: {
    motores: "Motores", motoresExplica: "Se bajan cuando los eliges: el sistema los instala después de que lo confirmes en la isla.",
    noEsta: "No está en este equipo", bajar: "Bajar", bajarDe: "Bajar {motor}", pesa: "{n} MB", bajado: "{motor}: listo para iniciar sesión.",
    iniciar: "Iniciar sesión", iniciarDe: "Iniciar sesión: {conexion}", titulo: "Iniciar sesión: {conexion}",
    esperandoIsla: "Confírmalo en la isla para empezar.", abrir: "Abrir el inicio de sesión", abreEnlace: "Abre el enlace e inicia sesión con tu cuenta.",
    codigoUsuario: "Escribe este código en la página:", pega: "Cuando la página te dé un código, pégalo aquí.",
    lista: "Listo: la cuenta quedó con la sesión iniciada.", fallo: "No se pudo iniciar sesión. {motivo}", cancelada: "Se canceló el inicio de sesión.",
    cancelar: "Cancelar", cerrar: "Cerrar", vence: "Si no terminas en 10 minutos, se cancela solo.",
  },

  cuentas: {
    titulo: "Cuentas y modelos",
    accion: "Cuenta",
    cambioAuto: {
      titulo: "Cambio automático", activado: "Activado", apagado: "Apagado", umbral: "Cambiar al {n} %",
      explica: "Cambia cuando el agente termina lo que está haciendo. Vuelve sola al renovarse.",
    },
    tarjeta: {
      principal: "Principal", respaldo: "Respaldo", enUso: "En uso", pronto: "Pronto", ventanaCorta: "Ventana corta", semana: "Semana",
      gastoMes: "Gasto del mes", estimado: "estimado", renueva: "se renueva {cuando}", usan: "La usan: {agentes}", nadie: "nadie por ahora",
    },
    sinMedidor: { texto: "Sin medidor. Te avisamos si llega al límite.", limite: "Límite alcanzado" },
    // "Iniciar sesión otra vez" quedó acortado (decisión del dueño al aceptar la maqueta).
    menu: { renombrar: "Renombrar", principal: "Hacer principal", iniciarSesion: "Iniciar sesión", quitar: "Quitar" },
    tipos: { planClaude: "Plan de Claude", claveAnthropic: "Clave de Anthropic", chatgpt: "ChatGPT para Codex", claveOpenai: "Clave de OpenAI", local: "Modelo local" },
    alta: {
      tipo: "Elige el tipo", sesion: "Inicia sesión en la página del proveedor", pegaClave: "Pega tu clave",
      llavero: "La guardamos en el llavero de tu equipo.", nombre: "Ponle un nombre", agregar: "Agregar cuenta",
    },
    condiciones: {
      texto: "Usas tus propias cuentas, con las condiciones de cada proveedor. Pasar de un plan a otro del mismo proveedor al llegar al límite es tu decisión.",
      enlace: "Qué permite cada proveedor", entendido: "Entendido",
    },
    ficha: { cuentaModelo: "Cuenta y modelo", siSeAcaba: "Si se acaba el cupo", planB: "Plan B", otroMotor: "Otro motor", local: "Modelo local", arrastra: "Arrastra para ordenar" },
    avisos: {
      va: "{cuenta} va en {n} %", paso: "{agente} pasó a {cuenta}. Vuelve a las {hora}.", volvio: "{agente} volvió a {cuenta}",
      ninguna: "Ninguna cuenta tiene cupo. Tu equipo vuelve a las {hora}.",
    },
    mapa: "En respaldo",
    // textos del esquema de DISENO 4.10 y de la principal ("sin dato"), propuestos en el informe
    ultimos: { titulo: "Últimos cambios", verTodos: "Ver todos" }, sinDato: "sin dato", pasoDe: "Paso {n} de 3", umbralEtiqueta: "Cambiar al", gasto: "USD {gasto} de {tope}",
    proveedor: { claude: "Claude", codex: "Codex", local: "Modelo local", antigravity: "Antigravity", servidor: "Servidor de tu empresa" },
    // ecosistema isla y app, fase 2: las conexiones que informa la isla. Solo lectura: se cambian desde la isla.
    conexiones: {
      titulo: "Conexiones de este equipo", explica: "Las informa la isla. Para cambiarlas, usa la isla.",
      buscar: "Buscar conexión", vacio: "No hay conexiones con esos filtros",
      columnas: { conexion: "Conexión", origen: "Origen", estado: "Estado", modelo: "Modelo", uso: "Uso", usan: "La usan" },
      origen: { equipo: "De este equipo", incluida: "Incluida con NexOS", servidor: "Servidor de tu empresa" },
      estado: { lista: "Lista", preparando: "Preparando", "sin-sesion": "Sin sesión", "sin-cupo": "Sin cupo", detenida: "Detenida", error: "Con error" },
      preparandoLocal: "Preparando el modelo local… {n} %", preparandoAvance: "Preparando… {n} %",
      predeterminada: "Predeterminada", sinCosto: "Sin costo", planNoInforma: "El plan no informa el uso", sinDato: "Sin dato de uso",
      todos: "Todos los agentes",
    },
    // NexOS 10g: el inicio de sesión de Codex por código de dispositivo (enlace oficial y código de un solo uso)
    codigo: {
      abrir: "Abrir la página de OpenAI", escribe: "Escribe este código en la página:", copiar: "Copiar el código", copiado: "Código copiado",
      vence: "El código vence a los 15 minutos. Si vence, pide otro.", otro: "Pedir otro código",
    },
    estados: { vacio: "Todavía no hay cuentas", agregarPrimera: "Agregar la primera", noCupo: "No pudimos leer el cupo", sesionOtraVez: "Hay que iniciar sesión otra vez" },
    quitar: { pregunta: "¿Quitar {cuenta}? Los agentes que la usan pasan a su respaldo.", si: "Quitar", no: "Cancelar" },
  },

  // 7.7 Listados (comunes)
  listados: {
    contador: "{desde}-{hasta} de {total}",
    pagina: "Página {n} de {total}",
    primera: "Primera", anterior: "Anterior", siguiente: "Siguiente", ultima: "Última", irA: "Ir a",
    compacta: "{n} de {total}",
    buscar: "Buscar", limpiar: "Limpiar",
    vacioFiltro: "No hay resultados con este filtro.", limpiarFiltros: "Limpiar filtros",
    exportar: "Exportar", exportados: "Se exportan {n} resultados",
  },

  // 7.8 Errores y avisos
  errores: {
    reintentar: "Reintentar",
    sinInternet: "No hay conexión. Revisa tu red.",
    instalacion: "No pudimos instalar el motor.", verDetalle: "Ver detalle",
    firma: "El instalador no pasó la verificación. No lo usamos.",
    sesion: "No se completó el inicio de sesión.", abrirDeNuevo: "Abrir de nuevo",
    sinCupo: "Tu plan llegó a su límite. Vuelve a las {hora}.",
    motorCaido: "{agente} se detuvo. Lo estamos levantando.",
    telegram: "La llave del bot no es válida. Cópiala otra vez.",
    telegramSinMensaje: "Todavía no nos llega tu mensaje.", volverABuscar: "Volver a buscar",
    guardar: "No se pudo guardar. Tus cambios siguen aquí.",
    carga: "No pudimos cargar esta lista.",
    nucleo: "No pudimos hablar con el motor del equipo.",
    avisoCuenta: "Un equipo que trabaja todo el día puede pasar el uso normal de tu plan. Tu proveedor decide.", entendido: "Entendido",
  },

  // Textos que DISENO 7 no traía: aprobados por el dueño el 27-nov-2026 ("de mentira" pasó a "de ejemplo").
  // La clave se llama `extra` (antes `propuestos`).
  extra: {
    // fase 5 (propuestos en el informe de la fase 5; DISENO 7.2 no los trae)
    // fase 11b (propuestos en el informe: DISENO trae "Cada lunes"; los demás días y combinaciones los necesitan las tareas de los rubros)
    dias: ["domingo", "lunes", "martes", "miércoles", "jueves", "viernes", "sábado"], lunesASabado: "Lunes a sábado", diasY: "{a} y {b}",
    deshacerIgual: "Se perderán estos cambios: {cambios}. ¿Deshacer igual?",
    historialCambios: "Historial de cambios", historialVacio: "Todavía no hay cambios",   // Ajustes, sección pedida por la principal (fase 11b)
    memoriaRecomienda: "Tu computadora tiene {n} GB: recomendamos {m} agentes trabajando a la vez. Los demás esperan su turno.",
    pegaCodigo: "Pega aquí el código", enviarCodigo: "Enviar código", pronto: "Pronto", conectado: "Conectado",
    motores: { claude: { nombre: "Claude Code", de: "de Anthropic" }, codex: { nombre: "Codex", de: "de OpenAI" },
      antigravity: { nombre: "Antigravity", de: "de Google" }, local: { nombre: "Modelo local", de: "en tu equipo" } },
    condiciones: "Condiciones oficiales", proveedores: {
      uso: "Uso", filas: ["Solo yo", "Mi equipo también", "Trabajo automático todo el día"],
      tuPlan: "Tu plan", clave: "Clave", consulta: "Consulta a tu proveedor",
    },
    cerrar: "Cerrar",
    filtros: "Filtros",
    listo: "Listo",
    porPagina: "Por página",
    paginas: "Páginas",
    seleccionarPagina: "Seleccionar la página",
    seleccionar: "Seleccionar {id}",
    quitarSeleccion: "Quitar selección",
    masAcciones: "Más acciones",
    navegacion: "Secciones",
    modo: "Modo",
    orden: "Orden",
    ordenAsc: "{col}, de menor a mayor",
    ordenDesc: "{col}, de mayor a menor",
    componentes: "Componentes de la interfaz",
    componentesApoyo: "Muestra de cada pieza con datos de ejemplo.",
    ejemplo: {
      campo: "Nombre del agente", campoApoyo: "Lo ves en el mapa y en Telegram.", campoError: "Escribe un nombre.",
      tarjetaTitulo: "Coordinador", tarjetaTexto: "Reparte el trabajo y responde primero.",
      cajonTitulo: "Ventas",
      tabla: "Pedidos de ejemplo",
    },
    atajos: "Atajos",
    enConstruccion: "En construcción.",
    yaResuelto: "Ya estaba resuelto por {por}.",
    irreversible: "No se puede deshacer",
    tu: "Tú",
    actividadVacia: "Todavía no hay actividad",
    estadoTarea: { hecha: "Hecha", fija: "Fija", parada: "Parada" },
    decidir: "Decidir",
    porTelegram: "Telegram",
    porApp: "la app",
    accionExacta: "Acción exacta",
    textoHabilidad: "Texto de la habilidad",
    unaVezCuando: "Una vez",
    pararSeleccionadas: "Parar seleccionadas",
    reasignarA: "Reasignar a",
    sinReanudar: "Reanudar llega cuando el núcleo guarde el contexto de la tarea.",
    nuevas: "Ver",
    papeleraNotas: "Notas olvidadas",
    nombres: "Nombre",
    tipoEntidad: { persona: "Persona", empresa: "Empresa" },
    notasDe: "Notas",
    guardarNota: "Guardar",
    textoNota: "Texto",
    agregarTexto: "Texto",
    agregarArchivo: "Archivo",
    archivoPesado: "El archivo pesa más de 5 MB.",
    significadoActivo: "Buscando por significado",
    confirmarSignificado: "Instalar",
    conversacionesBuscador: "Conversaciones en el buscador",
    papeleraVacia: "La papelera está vacía",
    papeleraApoyo: "Lo que quitas queda aquí 30 días. Después se borra.",
    mapaResumen: "Equipo de {n} agentes.",
    figura: "Figura {n}",
    fotoPesada: "La foto pesa más de 1 MB.",
    fotoTipo: "Usa una imagen PNG, JPG o WEBP.",
    subir: "Subir",
    bajar: "Bajar",
    quitarRegla: "Quitar regla",
    nuevaRegla: "Regla nueva",
    modelo: "Modelo",
    cuenta: "Cuenta",
    fuentes: { indice: "Siempre presente", memorias: "Sus memorias", cerebro: "Cerebro de la empresa", handoff: "En qué quedó", consulto: "Lo que consultó" },
    cantidadFuente: { indice: "{n} temas", memorias: "{n} notas", cerebro: "{n} notas", handoff: "{n} estados", consulto: "{n} hoy" },
    nota: "Nota",
    fecha: "Fecha",
    tipoNota: { persona: "Persona", proyecto: "Proyecto", forma: "Forma de trabajo", referencia: "Referencia" },
    sinHerramientas: "No hay herramientas con ese nombre.",
    permiso: "Permiso",
    desde: "Desde",
    quien: "Quién lo dio",
    persona: "Persona",
    idTelegram: "Id de Telegram",
    escritura: "Escritura",
    masAgentes: "Ver {n} agentes más en la lista",
    masAgente: "Ver 1 agente más en la lista",
    agentes: "Agentes",
    menuAgente: "Acciones del agente",
    vista: "Vista",
    porDonde: "Por dónde va",
    pestanaFicha: "Pestaña",
    leyendaAgentes: "Entre agentes",
    leyendaCerebro: "Al cerebro",
    estadoAprobacion: { pendiente: "Pendiente", aprobada: "Aprobada", rechazada: "Rechazada" },
    fechas: { hoy: "Hoy", siete: "Últimos 7 días", treinta: "Últimos 30 días" },
    muestras: {
      botones: "Botones", campos: "Campos", interruptor: "Interruptor", chips: "Chips", pestanas: "Pestañas", cajon: "Cajón",
      tarjetas: "Tarjetas", avisos: "Avisos", estados: "Estados de un listado", tabla: "Tabla con 1.000 filas",
      cargando: "Cargando", vacio: "Vacío", error: "Error", abrir: "Abrir cajón",
    },
  },
} as const;

export type Textos = typeof es;

/** Reemplaza {app} por el nombre de la app y {clave} por los valores dados. */
export function t(plantilla: string, valores: Record<string, string | number> = {}): string {
  return plantilla.replace(/\{(\w+)\}/g, (todo, clave: string) => {
    if (clave === "app") return NOMBRE_APP;
    const v = valores[clave];
    return v === undefined ? todo : String(v);
  });
}

/** Números con separador de miles al estilo de DISENO (1.234). */
export function miles(n: number): string {
  return new Intl.NumberFormat("es-ES", { useGrouping: "always" } as Intl.NumberFormatOptions).format(n);
}
