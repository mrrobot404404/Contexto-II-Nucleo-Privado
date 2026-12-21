"""Proyectos de Núcleo. Índice paginado, decisiones por proyecto y contexto acotado."""
import json
import re
import unicodedata
from pathlib import Path
from .mesa import SEED, DEMO, txt, uid, now, serialize, fp

ERP = "d98142f6-883b-4352-b5c8-bf33a1627404"
CAM = "48ca5244-5fc0-4c0b-931d-a94cd6116483"
BALA = "1560d8cb-b653-4d84-b636-6b2d023005d6"
TYPES = ("independiente","herramienta","infraestructura","proyecto")
SEEDS = [
 (ERP,"ERP Conde","independiente",
  "Núcleo organiza requisitos, decisiones y entregas. El ERP conserva su aplicación, sus permisos y sus datos. Repositorio privado mrrobot404404/Sistema-Conde-ERP.",
  ["Conciliar el corte 44 histórico (7f8d65d) con la rama de trabajo y sus entregas antes de asignar tareas.",
   "Catálogo y compras · revisar familias, sustitutos, proveedores y artículos pendientes.",
   "Ventas · revisar listas, escalas, promociones y persistencia de pedidos.",
   "Almacén · comprobar surtido parcial, embarques y entregas con folio propio.",
   "Finanzas · verificar los vínculos entre proveedores, tesorería y mayor.",
   "Producción y RH · revisar capacidad, trazabilidad y controles de calidad.",
   "Interfaz · comprobar navegación, favoritos, sesión y filtros en móvil y escritorio.",
   "Registrar por entrega el cambio, sus pruebas, el paquete y el punto de recuperación."]),
 (CAM,"Cámaras y almacenamiento","infraestructura",
  "Organizar el respaldo de grabaciones existentes. Reserva declarada de 300 GB en la PC de Nayeli y 100 GB en Bala. Comprobar el espacio real antes de copiar. Sin monitoreo automático.",
  ["Verificar rutas y espacio disponible en la PC de Nayeli y en el volumen nasaki_cctv de Bala.",
   "Precisar canales y fechas pendientes del grabador Hikvision. Revisar la copia parcial del 2 de diciembre.",
   "Probar la recuperación de un fragmento en carpeta temporal y verificar que se reproduce completo.",
   "Definir el reparto entre ambos destinos, documentar el resultado y mantener los originales."]),
 (BALA,"Bala · servidor","infraestructura",
  "Servidor Ubuntu para alojar servicios compartidos. La prueba actual funciona en PC. No hay un despliegue confirmado en Bala.",
  ["Revisar el espacio de datos y los respaldos antes de migrar proyectos.",
   "Probar el enlace privado de proyectos y el modelo local desde un teléfono.",
   "Comparar los datos al reabrir y registrar la decisión de despliegue."])
]
def flat(s):
    return ''.join(c for c in unicodedata.normalize("NFD",s.casefold()) if unicodedata.category(c)!='Mn')

def classify(idea):
    words=set(re.findall(r'[a-z]+',flat(idea)))
    if words & {'erp','ecosistema','plataforma','crm'}:
        return "independiente"
    if words & {'camara','camaras','grabaciones','servidor','almacenamiento','disco','respaldo','red','discos'}:
        return "infraestructura"
    if words & {'inventario','contar','conteo','existencias'}:
        return "herramienta"
    return "proyecto"

def init(m):
    if getattr(m,'_centro',False): return
    db=m.db
    with db:
        db.execute("CREATE TABLE IF NOT EXISTS espacios(p TEXT PRIMARY KEY REFERENCES projects(id), destino TEXT NOT NULL, nombre TEXT UNIQUE)")
        db.execute("CREATE TABLE IF NOT EXISTS bitacora_proyecto(n INTEGER PRIMARY KEY, p TEXT REFERENCES projects(id), folio TEXT UNIQUE, texto TEXT, fecha TEXT)")
        db.execute("CREATE INDEX IF NOT EXISTS notas_por_proyecto ON bitacora_proyecto(p,n)")
        for code,title,kind,goal,steps in SEEDS:
            if db.execute("select 1 from espacios where nombre=?",(code,)).fetchone(): continue
            row=db.execute("select id from projects where title=? collate nocase and kind!='inventario' limit 1",(title,)).fetchone()
            pid=row[0] if row else code
            if not row and not m.project(pid): m.create(pid,title,"general",goal,"","",steps)
            db.execute("insert or ignore into espacios values (?,?,?)",(pid,kind,code))
    m._centro=True

def detail(m,p):
    pr=m.project(p)
    if not pr or p==DEMO: raise ValueError("Proyecto no disponible.")
    row=m.db.execute("select destino,nombre from espacios where p=?",(p,)).fetchone()
    tag=row[0] if row else ("herramienta" if pr["kind"]=="inventario" else "proyecto")
    notes=[dict(r) for r in m.db.execute("select texto,fecha from bitacora_proyecto where p=? order by n desc limit 5",(p,))]
    return dict(project=pr,destino=tag,erp=bool(row and row[1]==ERP),notes=notes,rev=fp(pr["steps"]))

def packet(m,p,focus):
    with m.lock:
        init(m)
        d=detail(m,p)
    pr=d["project"]
    words=set(flat(focus).split())
    def score(item):
        return -len(words & set(flat(item["text"]).split()))
    steps=sorted((i for i in pr["steps"] if not i["done"]),key=score)[:3]
    return dict(title=pr["title"],kind=d["destino"],idea=pr["idea"][:420],
                starts=pr["starts"],ends=pr["ends"],steps=[s["text"][:170] for s in steps],
                ultima_nota=d["notes"][0]["texto"][:230] if d["notes"] else "",
                ajuste=focus[:320])

def serve(m,b):
    init(m)
    db=m.db
    op=b["op"];p=b.get("p")
    if op=="centro":
        off=b.get('offset',0)
        if type(off)!=int or not 0<=off<=10000000: raise ValueError('Página incorrecta.')
        key=txt(b.get("q",""),90,True)
        rows=[dict(x) for x in db.execute("""select t.id,t.title,
                    coalesce(e.destino,case when t.kind='inventario' then 'herramienta' else 'proyecto' end) destino
                    from projects t left join espacios e on e.p=t.id
                    where t.id<>? and instr(search_text(t.title),search_text(?))>0
                    order by case when e.nombre=? then 0 when t.id=? then 1 when e.nombre=? then 2 else 3 end,t.rowid desc
                    limit 13 offset ?""",(DEMO,key,ERP,SEED,CAM,off))]
        return dict(rows=rows[:12],more=len(rows)>12,instanceId=m.instance_id)
    if op=="orientar":
        idea=txt(b["idea"],800)
        kind=classify(idea)
        return dict(destino=kind,title=idea[:75],steps={
            "independiente":["Definir los usuarios y los datos propios del sistema.","Decidir la interfaz de integración con Núcleo.","Probar una función con datos ficticios."],
            "herramienta":["Importar y verificar el catálogo.","Practicar con una clave conocida.","Contar por ubicación y exportar el Excel."],
            "infraestructura":["Confirmar el equipo de destino y los recursos disponibles.","Probar el cambio en una muestra aislada.","Documentar la comprobación y el respaldo."],
            "proyecto":["Precisar qué resultado se necesita.","Preparar el primer paso y sus dependencias.","Comprobar y guardar el resultado."]}[kind])
    if op=="altaCentro":
        p=uid(p)
        kind=b.get("destino")
        if kind not in TYPES: raise ValueError("Elige el tipo de proyecto.")
        title=txt(b['title'])
        if not m.project(p):
            if db.execute("select id from projects where search_text(title)=search_text(?)",(title,)).fetchone():
                raise ValueError("Ya hay un proyecto con ese nombre. Ábrelo en el inicio.")
            with db:
                m.create(p,title,"inventario" if kind=="herramienta" else "general",txt(b["idea"],800),"","",b["steps"])
                db.execute("insert into espacios values(?,?,NULL)",(p,kind))
        return detail(m,p)
    d=detail(m,p)
    if op=="ficha": return d
    if op=="contexto": return packet(m,p,txt(b.get("focus",""),320,True))
    if op=="evidenciaERP" and d["erp"]:
        ref=Path(__file__).parent.parent / "erp-referencias.json"
        return {"refs":json.loads(ref.read_text("utf8")) if ref.is_file() else []}
    if op=="notaCentro":
        folio=uid(b["id"]);note=txt(b["texto"],600)
        with db:
            db.execute("insert or ignore into bitacora_proyecto(p,folio,texto,fecha) values(?,?,?,?)",(p,folio,note,now()))
            if not db.execute("select 1 from bitacora_proyecto where folio=? and p=? and texto=?",(folio,p,note)).fetchone():
                raise ValueError("Folio incompatible.")
    elif op=="pasoCentro":
        if d["rev"]!=b.get("rev"): raise ValueError("El plan cambió. Abre el proyecto de nuevo.")
        steps=d["project"]["steps"]
        if "index" in b:
            i=b["index"]
            if type(i)!=int or i<0 or i>=len(steps) or type(b.get("done"))!=bool: raise ValueError("Paso inválido.")
            steps[i]["done"]=b["done"]
        else:
            x=txt(b["texto"],400)
            if len(steps)>=60: raise ValueError("Límite de 60 pasos.")
            if not any(flat(i['text'])==flat(x) for i in steps): steps.append(dict(text=x,done=False))
        with db: db.execute("update projects set steps=? where id=?",(serialize(steps),p))
    else: raise ValueError("Operación desconocida.")
    return detail(m,p)

