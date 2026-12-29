"""Carga de la lista de empleados (Excel, CSV o texto pegado).

Solo interpreta la lista y decide que hacer con cada fila; no toca la base.
La primera fila puede traer encabezados (Numero, Nombre, Puesto, Sucursal,
Entrada, Salida, Tolerancia, Email). Sin encabezados: "numero, nombre" o solo
el nombre, uno por linea.
"""
import csv
import datetime
import io
import re
import unicodedata

MAX_FILAS = 1000
OPCIONALES = ('puesto', 'sucursal', 'email', 'hora_entrada', 'hora_salida', 'tolerancia_min')
DEFECTO = {'puesto': '', 'sucursal': '', 'email': '', 'hora_entrada': '09:00',
           'hora_salida': '18:00', 'tolerancia_min': 10}

_ENCABEZADOS = {
    'numero': ('NUMERO', 'NUM', 'NO', 'N', 'NUMERO DE EMPLEADO', 'NUM EMPLEADO', 'NO EMPLEADO', 'NO DE EMPLEADO', 'NUMERO EMPLEADO'),
    'nombre': ('NOMBRE', 'NOMBRES', 'NOMBRE COMPLETO', 'EMPLEADO', 'NOMBRE DEL EMPLEADO'),
    'apellidos': ('APELLIDO', 'APELLIDOS'),
    'puesto': ('PUESTO', 'CARGO'),
    'sucursal': ('SUCURSAL', 'AREA', 'TIENDA'),
    'email': ('EMAIL', 'E MAIL', 'CORREO', 'CORREO ELECTRONICO'),
    'hora_entrada': ('ENTRADA', 'HORA ENTRADA', 'HORA DE ENTRADA'),
    'hora_salida': ('SALIDA', 'HORA SALIDA', 'HORA DE SALIDA'),
    'tolerancia_min': ('TOLERANCIA', 'TOLERANCIA MIN', 'TOLERANCIA MINUTOS'),
}
_POR_NOMBRE = {alias: campo for campo, aliases in _ENCABEZADOS.items() for alias in aliases}


def clave(texto):
    """Mayusculas, sin acentos ni signos: para comparar nombres y encabezados."""
    t = unicodedata.normalize('NFKD', str(texto or '')).encode('ascii', 'ignore').decode('ascii')
    return ' '.join(re.sub(r'[^A-Z0-9]+', ' ', t.upper()).split())


def _texto(v):
    if v is None:
        return ''
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    if isinstance(v, (datetime.time, datetime.datetime)):
        return v.strftime('%H:%M')
    return ' '.join(str(v).split())


def _hora(v):
    m = re.match(r'^(\d{1,2}):(\d{2})(?::\d{2})?\s*([ap])?\.?\s*m?\.?$', v.lower())
    if not m:
        raise ValueError('hora no válida: ' + v)
    h, mi = int(m.group(1)), int(m.group(2))
    if m.group(3):
        if not 1 <= h <= 12:
            raise ValueError('hora no válida: ' + v)
        h = h % 12 + (12 if m.group(3) == 'p' else 0)
    if h > 23 or mi > 59:
        raise ValueError('hora no válida: ' + v)
    return '%02d:%02d' % (h, mi)


def _celdas_excel(datos):
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(datos), data_only=True, read_only=True)
    try:
        return [list(f) for f in wb.active.iter_rows(values_only=True)]
    finally:
        wb.close()


def _celdas_texto(texto):
    lineas = [l for l in texto.lstrip('\ufeff').splitlines() if l.strip()]
    if not lineas:
        return []
    sep = next((s for s in ('\t', ';', ',') if any(s in l for l in lineas)), None)
    if sep:
        return list(csv.reader(lineas, delimiter=sep))
    # "101 PEREZ LOPEZ ANA" o solo el nombre
    filas = []
    for l in lineas:
        m = re.match(r'^\s*(\d+)[\s.)\-]+(.+)$', l)
        filas.append([m.group(1), m.group(2)] if m else [l])
    return filas


def leer(archivo=None, nombre_archivo='', texto=''):
    """Devuelve una lista de dicts {fila, numero, nombre, ...solo lo que trae}."""
    if archivo:
        ext = nombre_archivo.lower().rsplit('.', 1)[-1]
        if ext in ('xlsx', 'xlsm'):
            try:
                celdas = _celdas_excel(archivo)
            except Exception:
                raise ValueError('No se pudo leer el Excel. Guárdalo como .xlsx y vuelve a intentar.')
        elif ext in ('csv', 'txt'):
            try:
                t = archivo.decode('utf-8-sig')
            except UnicodeDecodeError:
                t = archivo.decode('cp1252', 'replace')
            celdas = _celdas_texto(t)
        else:
            raise ValueError('Usa un archivo .xlsx o .csv.')
    else:
        celdas = _celdas_texto(texto or '')

    filas = [(i, [_texto(c) for c in f]) for i, f in enumerate(celdas, 1)]
    filas = [(i, f) for i, f in filas if any(f)]
    if not filas:
        raise ValueError('La lista está vacía.')

    # Encabezados en alguna de las primeras 10 filas (puede haber un titulo arriba)
    cols = None
    for n, (_, f) in enumerate(filas[:10]):
        mapa = {}
        for j, c in enumerate(f):
            campo = _POR_NOMBRE.get(clave(c))
            if campo and campo not in mapa:
                mapa[campo] = j
        if 'nombre' in mapa:
            cols, filas = mapa, filas[n + 1:]
            break
    if cols is None:
        con_numero = any(len(f) > 1 and f[0].isdigit() for _, f in filas)
        cols = {'numero': 0, 'nombre': 1} if con_numero else {'nombre': 0}
    if not filas:
        raise ValueError('Solo vienen los encabezados, sin empleados.')
    if len(filas) > MAX_FILAS:
        raise ValueError('La lista pasa de %d empleados.' % MAX_FILAS)

    salida = []
    for i, f in filas:
        d = {'fila': i}
        for campo, j in cols.items():
            if j < len(f) and f[j]:
                d[campo] = f[j]
        apellidos = d.pop('apellidos', '')
        d['nombre'] = (apellidos + ' ' + d.get('nombre', '')).strip().upper()[:120]
        salida.append(d)
    return salida


def _limpiar(d):
    """Valida los campos opcionales que trae la fila."""
    datos = {}
    for k in ('puesto', 'sucursal'):
        if k in d:
            datos[k] = d[k][:120]
    if 'email' in d:
        if '@' not in d['email']:
            raise ValueError('email no válido: ' + d['email'])
        datos['email'] = d['email'].lower()[:120]
    for k in ('hora_entrada', 'hora_salida'):
        if k in d:
            datos[k] = _hora(d[k])
    if 'tolerancia_min' in d:
        if not d['tolerancia_min'].isdigit() or int(d['tolerancia_min']) > 240:
            raise ValueError('tolerancia no válida: ' + d['tolerancia_min'])
        datos['tolerancia_min'] = int(d['tolerancia_min'])
    return datos


def _valor(k, v):
    if k in ('hora_entrada', 'hora_salida'):
        return (v or '')[:5]
    return v if v is not None else ''


def planear(filas, existentes):
    """Decide por fila: nuevo / actualizar / igual / error. No borra a nadie."""
    por_numero = {str(e['numero']): e for e in existentes}
    por_nombre = {}
    for e in existentes:
        por_nombre.setdefault(clave(e['nombre']), []).append(e)
    pedidos = [d['numero'] for d in filas if d.get('numero')]
    ocupados = [int(n) for n in list(por_numero) + pedidos if n.isdigit() and len(n) >= 3]
    siguiente = max([100] + ocupados) + 1

    plan, vistos_num, vistos_nom = [], set(), set()
    for d in filas:
        r = {'fila': d['fila'], 'numero': d.get('numero', ''), 'nombre': d['nombre'],
             'accion': 'error', 'detalle': '', 'id': None, 'datos': {}}
        plan.append(r)
        k = clave(d['nombre'])
        if not k:
            r['detalle'] = 'Falta el nombre'
            continue
        if r['numero'] and not re.match(r'^\d{1,10}$', r['numero']):
            r['detalle'] = 'El número solo puede llevar dígitos'
            continue
        if k in vistos_nom:
            r['detalle'] = 'Nombre repetido en la lista'
            continue
        if r['numero'] and r['numero'] in vistos_num:
            r['detalle'] = 'Número repetido en la lista'
            continue
        try:
            datos = _limpiar(d)
        except ValueError as ex:
            r['detalle'] = str(ex)[:1].upper() + str(ex)[1:]
            continue
        iguales = por_nombre.get(k, [])
        if len(iguales) > 1:
            r['detalle'] = 'Hay varios empleados con ese nombre; edítalo a mano'
            continue
        actual = iguales[0] if iguales else None
        duenio = por_numero.get(r['numero']) if r['numero'] else None
        if duenio and duenio is not actual and not actual:
            r['detalle'] = 'El número ya es de ' + duenio['nombre']
            continue
        vistos_nom.add(k)
        if actual:
            cambios = {c: v for c, v in datos.items() if _valor(c, actual.get(c)) != v}
            r['id'], r['datos'] = actual['id'], cambios
            r['accion'] = 'actualizar' if cambios else 'igual'
            r['detalle'] = 'Ya existe'
            if r['numero'] and r['numero'] != str(actual['numero']):
                r['detalle'] += '; conserva su número %s' % actual['numero']
            if not actual.get('activo', True):
                r['detalle'] += '; está dado de baja'
            r['numero'] = str(actual['numero'])
        else:
            if not r['numero']:
                r['numero'] = str(siguiente)
                siguiente += 1
            r['accion'] = 'nuevo'
            # PostgREST exige las mismas columnas en todas las filas de un alta en bloque
            r['datos'] = dict(DEFECTO, **datos, numero=r['numero'], nombre=d['nombre'], pin_hash='')
        vistos_num.add(r['numero'])
    return plan
