"""
Carga datos de demostración: categorías, 500 productos, 60 clientes y 400 ventas.

    python manage.py cargar_demo            # carga si no existen datos demo
    python manage.py cargar_demo --reset    # borra los datos demo y los vuelve a cargar

Los datos demo se identifican por el código de producto (prefijo PRD-) y por las
cédulas de cliente generadas con semilla fija (prefijo 10, 10 dígitos).
"""

import random
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from clientes.models import Cliente
from productos.models import Categoria, Producto
from ventas.models import DetalleVenta, Venta

SEMILLA = 2026
N_PRODUCTOS = 500
N_CLIENTES = 60
N_VENTAS = 400
PREFIJO_PRODUCTO = 'PRD-'

CATALOGO = {
    'Abarrotes': (
        'Alimentos de despensa y granos',
        ['Arroz', 'Azúcar', 'Frijol', 'Lenteja', 'Aceite', 'Pasta', 'Harina de maíz', 'Café molido', 'Chocolate de mesa', 'Panela', 'Sal', 'Avena'],
        ['Diana', 'Roa', 'Doria', 'Premier', 'Colcafé', 'Corona', 'La Muñeca', 'Quaker', 'Sello Rojo', 'Manuelita'],
        ['500 g', '1 kg', '2.5 kg', '1 L', '250 g', '3 kg'],
        (2500, 28000),
    ),
    'Bebidas': (
        'Gaseosas, jugos, agua y energizantes',
        ['Gaseosa', 'Jugo de naranja', 'Agua sin gas', 'Té helado', 'Bebida energizante', 'Malta', 'Agua con gas', 'Jugo de mora'],
        ['Postobón', 'Coca-Cola', 'Hit', 'Cristal', 'Mr. Tea', 'Pony Malta', 'Brisa', 'Speed Max'],
        ['250 ml', '400 ml', '1.5 L', '2 L', '600 ml', 'Six pack'],
        (1500, 18000),
    ),
    'Aseo del hogar': (
        'Limpieza y cuidado del hogar',
        ['Detergente en polvo', 'Jabón líquido', 'Limpiapisos', 'Blanqueador', 'Suavizante', 'Lavaloza', 'Esponjas', 'Desinfectante'],
        ['Fab', 'Ariel', 'Fabuloso', 'Clorox', 'Suavitel', 'Axion', 'Bonaropa', 'Límpido'],
        ['500 ml', '1 L', '2 L', '1 kg', '3 kg', 'x3 und'],
        (3000, 42000),
    ),
    'Cuidado personal': (
        'Higiene y cuidado personal',
        ['Shampoo', 'Crema dental', 'Jabón de baño', 'Desodorante', 'Acondicionador', 'Crema corporal', 'Cepillo dental', 'Protector solar'],
        ['Sedal', 'Colgate', 'Protex', 'Rexona', 'Pantene', 'Nivea', 'Oral-B', 'Dove'],
        ['100 ml', '200 ml', '400 ml', '75 ml', 'x3 und', '150 g'],
        (3500, 45000),
    ),
    'Lácteos': (
        'Leche, quesos y derivados',
        ['Leche entera', 'Leche deslactosada', 'Queso campesino', 'Yogur', 'Kumis', 'Mantequilla', 'Queso mozzarella', 'Arequipe'],
        ['Alpina', 'Colanta', 'Alquería', 'Parmalat', 'Algarra', 'Proleche'],
        ['200 ml', '1 L', '250 g', '500 g', '1.1 L', 'x6 und'],
        (2000, 25000),
    ),
    'Snacks y confitería': (
        'Pasabocas, galletas y dulces',
        ['Papas fritas', 'Galletas de soda', 'Chocolatina', 'Maní salado', 'Chicles', 'Galletas rellenas', 'Rosquitas', 'Gomitas'],
        ['Margarita', 'Festival', 'Jet', 'La Especial', 'Trident', 'Noel', 'Ramo', 'Super Coco'],
        ['30 g', '115 g', 'x12 und', '200 g', 'x6 und', '45 g'],
        (800, 15000),
    ),
    'Ferretería': (
        'Herramientas y materiales',
        ['Martillo', 'Destornillador', 'Cinta aislante', 'Tornillos', 'Llave inglesa', 'Pegante', 'Brocha', 'Bombillo LED'],
        ['Stanley', 'Truper', '3M', 'Black+Decker', 'Pegaucho', 'Bellota', 'Philips', 'Sylvania'],
        ['Mediano', 'Grande', 'x50 und', '12 W', '9 W', 'Set'],
        (4000, 95000),
    ),
    'Papelería': (
        'Útiles escolares y de oficina',
        ['Cuaderno', 'Lapicero', 'Resma de papel', 'Marcador', 'Carpeta', 'Cinta adhesiva', 'Lápiz', 'Borrador'],
        ['Norma', 'Kilométrico', 'Reprograf', 'Sharpie', 'Faber-Castell', 'Scribe', 'Pelikan'],
        ['100 hojas', 'x12 und', 'Carta', 'Oficio', 'Negro', 'Azul'],
        (1000, 32000),
    ),
    'Tecnología': (
        'Accesorios electrónicos',
        ['Cable USB-C', 'Cargador', 'Audífonos', 'Mouse inalámbrico', 'Memoria USB', 'Teclado', 'Power bank', 'Parlante bluetooth'],
        ['Xiaomi', 'Samsung', 'Logitech', 'Kingston', 'JBL', 'Genius', 'Sony', 'Anker'],
        ['1 m', '2 m', '32 GB', '64 GB', '10000 mAh', 'Negro'],
        (15000, 220000),
    ),
    'Hogar y cocina': (
        'Utensilios y menaje',
        ['Olla', 'Sartén', 'Juego de cubiertos', 'Vaso de vidrio', 'Toalla', 'Recipiente hermético', 'Cuchillo', 'Tabla de picar'],
        ['Imusa', 'Tramontina', 'Rimax', 'Corona', 'Umco', 'Haceb'],
        ['20 cm', '24 cm', 'x6 und', 'x4 und', 'Grande', 'Mediano'],
        (6000, 120000),
    ),
}

NOMBRES = [
    'Andrés', 'Camila', 'Juan', 'Valentina', 'Santiago', 'Daniela', 'Carlos', 'María', 'Felipe', 'Laura',
    'Sebastián', 'Natalia', 'Luis', 'Paula', 'Diego', 'Sofía', 'Jorge', 'Juliana', 'Alejandro', 'Carolina',
    'Mateo', 'Isabella', 'Óscar', 'Mariana', 'Ricardo', 'Andrea', 'Héctor', 'Diana', 'Fernando', 'Gabriela',
]
APELLIDOS = [
    'Gómez', 'Rodríguez', 'Martínez', 'López', 'García', 'Hernández', 'Pérez', 'Sánchez', 'Ramírez', 'Torres',
    'Díaz', 'Moreno', 'Vargas', 'Rojas', 'Castro', 'Jiménez', 'Muñoz', 'Ortiz', 'Restrepo', 'Ospina',
    'Cárdenas', 'Mejía', 'Quintero', 'Salazar', 'Zapata', 'Arango', 'Montoya', 'Villegas', 'Patiño', 'Correa',
]
CIUDADES = ['Bogotá', 'Medellín', 'Cali', 'Barranquilla', 'Cartagena', 'Bucaramanga', 'Pereira', 'Manizales', 'Cúcuta', 'Santa Marta']
VIAS = ['Calle', 'Carrera', 'Avenida', 'Transversal', 'Diagonal']
DOMINIOS = ['gmail.com', 'hotmail.com', 'outlook.com', 'yahoo.com']
MOTIVOS_ANULACION = [
    'Cliente desistió de la compra',
    'Error en la cantidad registrada',
    'Producto equivocado en la factura',
    'Devolución por producto defectuoso',
    'Venta duplicada por error',
]

CENTAVOS = Decimal('0.01')


def _sin_tildes(texto):
    tabla = str.maketrans('áéíóúÁÉÍÓÚñÑ', 'aeiouAEIOUnN')
    return texto.translate(tabla)


def _cedulas_demo(rnd):
    cedulas = set()
    while len(cedulas) < N_CLIENTES:
        cedulas.add(str(rnd.randint(1000000000, 1099999999)))
    return sorted(cedulas)


class Command(BaseCommand):
    help = 'Carga datos de demostración (categorías, 500 productos, 60 clientes, 400 ventas).'

    def add_arguments(self, parser):
        parser.add_argument('--reset', action='store_true', help='Borra los datos demo existentes antes de cargar.')

    def handle(self, *args, reset=False, **options):
        rnd = random.Random(SEMILLA)
        cedulas = _cedulas_demo(random.Random(SEMILLA + 1))

        usuarios = list(get_user_model().objects.filter(is_active=True).order_by('pk'))
        if not usuarios:
            raise CommandError('No hay usuarios activos. Cree al menos uno antes de cargar ventas.')
        vendedores = [u for u in usuarios if getattr(u, 'rol', '') == 'VENDEDOR'] or usuarios
        administradores = [u for u in usuarios if getattr(u, 'rol', '') == 'ADMINISTRADOR' or u.is_superuser] or usuarios

        with transaction.atomic():
            if reset:
                self._borrar(cedulas)
            elif Producto.objects.filter(codigo__startswith=PREFIJO_PRODUCTO).exists() or \
                    Cliente.objects.filter(identificacion__in=cedulas).exists():
                self.stdout.write(self.style.WARNING('Ya existen datos demo. Use --reset para recargarlos.'))
                return

            categorias = self._categorias()
            productos = self._productos(rnd, categorias)
            clientes = self._clientes(rnd, cedulas)
            n_ventas, n_anuladas = self._ventas(rnd, productos, clientes, vendedores, administradores)

        self.stdout.write(self.style.SUCCESS(
            f'Datos demo cargados: {len(categorias)} categorías, {len(productos)} productos, '
            f'{len(clientes)} clientes, {n_ventas} ventas ({n_anuladas} anuladas).'
        ))

    # ------------------------------------------------------------------ borrar
    def _borrar(self, cedulas):
        ventas = Venta.objects.filter(cliente__identificacion__in=cedulas) | \
            Venta.objects.filter(detalles__producto__codigo__startswith=PREFIJO_PRODUCTO)
        ids = list(ventas.values_list('pk', flat=True).distinct())
        DetalleVenta.objects.filter(venta_id__in=ids).delete()
        Venta.objects.filter(pk__in=ids).delete()
        Producto.objects.filter(codigo__startswith=PREFIJO_PRODUCTO).delete()
        Cliente.objects.filter(identificacion__in=cedulas).delete()
        self.stdout.write(f'Datos demo anteriores eliminados ({len(ids)} ventas).')

    # -------------------------------------------------------------- categorías
    def _categorias(self):
        categorias = {}
        for nombre, (descripcion, *_rest) in CATALOGO.items():
            cat, _ = Categoria.objects.get_or_create(nombre=nombre, defaults={'descripcion': descripcion})
            categorias[nombre] = cat
        return categorias

    # --------------------------------------------------------------- productos
    def _productos(self, rnd, categorias):
        nuevos, usados = [], set()
        nombres_cat = list(CATALOGO.keys())
        i = 0
        while len(nuevos) < N_PRODUCTOS:
            cat_nombre = nombres_cat[i % len(nombres_cat)]
            i += 1
            _desc, tipos, marcas, presentaciones, (pmin, pmax) = CATALOGO[cat_nombre]
            nombre = f'{rnd.choice(tipos)} {rnd.choice(marcas)} {rnd.choice(presentaciones)}'
            if nombre in usados:
                continue
            usados.add(nombre)

            precio = Decimal(rnd.randrange(pmin, pmax, 100))
            margen = Decimal(rnd.uniform(0.15, 0.45)).quantize(Decimal('0.0001'))
            costo = (precio / (1 + margen)).quantize(Decimal('1'), rounding=ROUND_HALF_UP)
            stock_minimo = rnd.randint(5, 20)
            stock = rnd.randint(20, 300)
            if rnd.random() < 0.05:  # algunos con stock bajo
                stock = rnd.randint(0, stock_minimo)
            n = len(nuevos) + 1
            nuevos.append(Producto(
                codigo=f'{PREFIJO_PRODUCTO}{n:04d}',
                nombre=nombre,
                descripcion=f'{nombre} · {cat_nombre.lower()}.',
                categoria=categorias[cat_nombre],
                precio_venta=precio,
                costo=costo,
                stock=stock,
                stock_minimo=stock_minimo,
                activo=rnd.random() > 0.02,
            ))
        Producto.objects.bulk_create(nuevos, batch_size=250)
        return list(Producto.objects.filter(codigo__startswith=PREFIJO_PRODUCTO).order_by('pk'))

    # ---------------------------------------------------------------- clientes
    def _clientes(self, rnd, cedulas):
        nuevos = []
        for cedula in cedulas:
            nombre = rnd.choice(NOMBRES)
            apellido = f'{rnd.choice(APELLIDOS)} {rnd.choice(APELLIDOS)}'
            usuario_mail = _sin_tildes(f'{nombre}.{apellido.split()[0]}{rnd.randint(1, 99)}').lower()
            nuevos.append(Cliente(
                identificacion=cedula,
                nombre=nombre,
                apellido=apellido,
                telefono=f'3{rnd.randint(0, 2)}{rnd.randint(0, 9)} {rnd.randint(100, 999)} {rnd.randint(1000, 9999)}',
                email=f'{usuario_mail}@{rnd.choice(DOMINIOS)}',
                direccion=f'{rnd.choice(VIAS)} {rnd.randint(1, 150)} # {rnd.randint(1, 99)}-{rnd.randint(1, 99)}, '
                          f'{rnd.choice(CIUDADES)}',
                activo=rnd.random() > 0.05,
            ))
        Cliente.objects.bulk_create(nuevos)
        clientes = list(Cliente.objects.filter(identificacion__in=cedulas).order_by('pk'))
        ahora = timezone.now()
        for c in clientes:  # fechas de registro repartidas en los últimos ~14 meses
            Cliente.objects.filter(pk=c.pk).update(fecha_registro=ahora - timedelta(days=rnd.randint(380, 430)))
        return clientes

    # ------------------------------------------------------------------ ventas
    def _ventas(self, rnd, productos, clientes, vendedores, administradores):
        ahora = timezone.now()
        activos_cli = [c for c in clientes if c.activo] or clientes
        vendibles = [p for p in productos if p.activo]
        fechas = sorted(
            ahora - timedelta(days=rnd.randint(0, 364), hours=rnd.randint(0, 10), minutes=rnd.randint(0, 59))
            for _ in range(N_VENTAS)
        )
        fechas = [f.replace(hour=max(8, min(f.hour, 19))) for f in fechas]

        detalles, n_anuladas, n_ventas = [], 0, 0
        for fecha in fechas:
            anulada = rnd.random() < 0.05
            lineas = []
            while not lineas:  # reintenta si todos los productos elegidos están sin stock
                for p in rnd.sample(vendibles, rnd.randint(1, 5)):
                    cantidad = rnd.randint(1, 4)
                    if not anulada and cantidad > p.stock:
                        cantidad = p.stock
                    if cantidad >= 1:
                        lineas.append((p, cantidad))

            venta = Venta(
                cliente=rnd.choice(activos_cli),
                vendedor=rnd.choice(vendedores),
                fecha=fecha,
                observaciones=rnd.choice(['', '', '', 'Pago en efectivo', 'Pago con tarjeta', 'Entrega a domicilio']),
            )
            subtotal_venta = Decimal('0.00')
            filas = []
            for p, cantidad in lineas:
                subtotal = (p.precio_venta * cantidad).quantize(CENTAVOS, rounding=ROUND_HALF_UP)
                subtotal_venta += subtotal
                filas.append(DetalleVenta(producto=p, cantidad=cantidad, precio_unitario=p.precio_venta, subtotal=subtotal))
                if not anulada:  # las anuladas ya devolvieron el inventario
                    p.stock -= cantidad
            venta.subtotal = subtotal_venta
            venta.impuesto = Decimal('0.00')
            venta.total = subtotal_venta
            if anulada:
                n_anuladas += 1
                venta.estado = Venta.Estado.ANULADA
                venta.anulada_por = rnd.choice(administradores)
                venta.fecha_anulacion = min(fecha + timedelta(hours=rnd.randint(1, 72)), ahora)
                venta.motivo_anulacion = rnd.choice(MOTIVOS_ANULACION)
            venta.save()
            n_ventas += 1
            for d in filas:
                d.venta = venta
            detalles.extend(filas)

        DetalleVenta.objects.bulk_create(detalles, batch_size=500)
        Producto.objects.bulk_update(productos, ['stock'], batch_size=250)
        return n_ventas, n_anuladas
