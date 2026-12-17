"""Catálogo inicial de servicios con precio sugerido (USD, mercado Texas, taller independiente BMW).

Base usada: mano de obra ~$140/hora (tiempos de referencia del fabricante) y partes OEM/OE a precio de
mostrador. Son precios de partida: el taller los ajusta en Catálogo de servicios.
"""

# (categoría, nombre en español, nombre en inglés, mano de obra, partes, servicio programado ligado)
SERVICIOS = [
    # Mantenimiento
    ("mantenimiento", "Cambio de aceite sintético y filtro (BMW)", "Synthetic oil & filter service (BMW LL-01 / LL-17FE+)", 45, 95, "Cambio de aceite y filtro"),
    ("mantenimiento", "Cambio de aceite y filtro (otras marcas)", "Full synthetic oil & filter change", 30, 55, "Cambio de aceite y filtro"),
    ("mantenimiento", "Filtro de aire del motor", "Engine air filter replacement", 25, 45, "Filtro de aire del motor"),
    ("mantenimiento", "Microfiltro de cabina", "Cabin air microfilter replacement", 35, 55, "Microfiltro de cabina"),
    ("mantenimiento", "Bujías (motor 6 cilindros)", "Spark plug replacement (6-cylinder)", 210, 120, "Bujías"),
    ("mantenimiento", "Bujías (motor 4 cilindros)", "Spark plug replacement (4-cylinder)", 140, 80, "Bujías"),
    ("mantenimiento", "Cambio de líquido de frenos", "Brake fluid flush (DOT 4)", 95, 25, "Líquido de frenos"),
    ("mantenimiento", "Cambio de refrigerante", "Coolant flush & refill (BMW coolant)", 140, 60, "Refrigerante"),
    ("mantenimiento", "Servicio de transmisión automática (ZF 8HP)", "Automatic transmission service (ZF 8HP fluid, pan & filter)", 280, 360, "Aceite de transmisión automática"),
    ("mantenimiento", "Aceite del diferencial", "Differential fluid service", 85, 55, None),
    ("mantenimiento", "Aceite de caja de transferencia (xDrive)", "Transfer case fluid service (xDrive)", 85, 60, None),
    ("mantenimiento", "Plumas limpiaparabrisas", "Wiper blade replacement", 15, 45, None),
    # Frenos
    ("frenos", "Pastillas de freno delanteras y sensor", "Front brake pads & wear sensor", 165, 120, "Revisión de frenos"),
    ("frenos", "Pastillas de freno traseras y sensor", "Rear brake pads & wear sensor", 165, 110, "Revisión de frenos"),
    ("frenos", "Pastillas y discos delanteros", "Front brake pads, rotors & wear sensor", 260, 330, "Revisión de frenos"),
    ("frenos", "Pastillas y discos traseros", "Rear brake pads, rotors & wear sensor", 240, 290, "Revisión de frenos"),
    ("frenos", "Inspección de frenos", "Brake system inspection", 50, 0, "Revisión de frenos"),
    # Diagnóstico y eléctrico
    ("diagnostico", "Diagnóstico por computadora", "Computer diagnostic scan (ISTA)", 150, 0, None),
    ("diagnostico", "Diagnóstico eléctrico (por hora)", "Electrical diagnosis (per hour)", 150, 0, None),
    ("diagnostico", "Programación / codificación de módulos", "Module programming / coding", 175, 0, None),
    ("diagnostico", "Batería nueva con registro (BMW)", "Battery replacement & registration (BMW)", 95, 260, None),
    ("diagnostico", "Prueba de batería y sistema de carga", "Battery & charging system test", 45, 0, None),
    ("diagnostico", "Reemplazo de alternador", "Alternator replacement", 280, 520, None),
    ("diagnostico", "Reemplazo de motor de arranque", "Starter motor replacement", 350, 420, None),
    # Motor
    ("motor", "Junta de tapa de punterías", "Valve cover gasket replacement", 420, 260, None),
    ("motor", "Junta de base del filtro de aceite", "Oil filter housing gasket replacement", 420, 70, None),
    ("motor", "Junta del cárter de aceite", "Oil pan gasket replacement", 750, 120, None),
    ("motor", "Bobina de encendido (cada una)", "Ignition coil replacement (each)", 35, 85, None),
    ("motor", "Válvula PCV / separador de aceite", "PCV / crankcase vent valve replacement", 140, 110, None),
    ("motor", "Banda de accesorios y tensor", "Serpentine belt & tensioner replacement", 140, 170, None),
    ("motor", "Limpieza de válvulas de admisión (walnut blasting)", "Intake valve carbon cleaning (walnut blasting)", 560, 60, None),
    # Enfriamiento y A/C
    ("enfriamiento", "Bomba de agua eléctrica y termostato", "Electric water pump & thermostat replacement", 420, 780, None),
    ("enfriamiento", "Termostato", "Thermostat replacement", 210, 180, None),
    ("enfriamiento", "Tanque de expansión de refrigerante", "Coolant expansion tank replacement", 105, 110, None),
    ("enfriamiento", "Radiador", "Radiator replacement", 350, 420, None),
    ("enfriamiento", "Diagnóstico de aire acondicionado", "A/C performance diagnosis", 120, 0, None),
    ("enfriamiento", "Recarga de aire acondicionado", "A/C evacuate & recharge", 140, 70, None),
    # Transmisión y tracción
    ("transmision", "Clutch completo (transmisión manual)", "Clutch kit replacement (manual transmission)", 1120, 850, None),
    ("transmision", "Soporte central de la flecha cardán", "Driveshaft center support bearing replacement", 420, 240, None),
    ("transmision", "Soportes de motor y transmisión", "Engine & transmission mounts replacement", 350, 320, None),
    # Suspensión y dirección
    ("suspension", "Brazos de control delanteros (par)", "Front control arms replacement (pair)", 280, 420, None),
    ("suspension", "Bujes de brazo de empuje (thrust arm)", "Thrust arm bushings replacement", 280, 180, None),
    ("suspension", "Amortiguadores delanteros (par)", "Front struts replacement (pair)", 420, 560, None),
    ("suspension", "Amortiguadores traseros (par)", "Rear shocks replacement (pair)", 280, 380, None),
    ("suspension", "Terminales de dirección (par)", "Outer tie rod ends replacement (pair)", 140, 120, None),
    ("suspension", "Bieletas de barra estabilizadora (par)", "Sway bar links replacement (pair)", 105, 90, None),
    # Llantas y alineación
    ("llantas", "Alineación de 4 ruedas", "4-wheel alignment", 150, 0, None),
    ("llantas", "Rotación y balanceo de llantas", "Tire rotation & balance", 70, 0, "Rotación y revisión de llantas"),
    ("llantas", "Montaje y balanceo (4 llantas)", "Mount & balance (4 tires)", 110, 20, None),
    ("llantas", "Reparación de ponchadura", "Flat tire repair", 35, 10, None),
    # Inspecciones
    ("inspeccion", "Inspección general multipunto", "Multi-point vehicle inspection", 60, 0, "Inspección general (vehicle check)"),
    ("inspeccion", "Inspección pre-compra", "Pre-purchase inspection", 180, 0, None),
    # Otros
    ("otros", "Mano de obra general (por hora)", "General labor (per hour)", 140, 0, None),
]
