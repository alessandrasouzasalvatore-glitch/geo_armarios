import os,io,csv,json,re,unicodedata
from collections import Counter
from datetime import datetime,timezone
from flask import Flask,request,jsonify,render_template,session,redirect,url_for
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import UniqueConstraint
from werkzeug.security import generate_password_hash,check_password_hash
from openpyxl import load_workbook
import xlrd
app=Flask(__name__);app.secret_key=os.environ.get('SECRET_KEY',os.urandom(32))
url=os.environ.get('DATABASE_URL','sqlite:///armarios.db').replace('postgres://','postgresql://',1)
app.config.update(SQLALCHEMY_DATABASE_URI=url,SQLALCHEMY_TRACK_MODIFICATIONS=False,MAX_CONTENT_LENGTH=20*1024*1024,SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE='Lax',SESSION_COOKIE_SECURE=os.environ.get('HTTPS_ONLY')=='1')
db=SQLAlchemy(app)
class User(db.Model):
 id=db.Column(db.Integer,primary_key=True);username=db.Column(db.String(100),unique=True,nullable=False);password=db.Column(db.String(255),nullable=False);role=db.Column(db.String(20),default='viewer')
class Cabinet(db.Model):
 id=db.Column(db.Integer,primary_key=True);code=db.Column(db.String(200),unique=True,nullable=False);data=db.Column(db.JSON,nullable=False,default=dict);sources=db.Column(db.JSON,default=list);updated=db.Column(db.DateTime,default=lambda:datetime.now(timezone.utc))
class ImportLog(db.Model):
 id=db.Column(db.Integer,primary_key=True);name=db.Column(db.String(255));added=db.Column(db.Integer);updated=db.Column(db.Integer);errors=db.Column(db.JSON);date=db.Column(db.DateTime,default=lambda:datetime.now(timezone.utc))
def norm(s):return ''.join(c for c in unicodedata.normalize('NFKD',str(s or '').upper()) if not unicodedata.combining(c)).strip()
def canonical(d):
 out={}
 for k,v in d.items():
  if k is None:continue
  k=str(k).strip();v=v if v is not None else ''
  out[k]=v
 return out
def code_of(d):return str(next((v for k,v in d.items() if norm(k) in ('ARMARIO','NUMERO DO ARMARIO','CODIGO DO ARMARIO') and str(v).strip()),'')).strip()
def val(d,*names):
 for name in names:
  for k,v in d.items():
   if norm(k)==norm(name) and str(v).strip():return v
 return ''
def coords(d):
  try:
   a=float(str(val(d,'LATITUDE')).replace(',','.'));b=float(str(val(d,'LONGITUDE')).replace(',','.'))
   return (a,b) if -90<=a<=90 and -180<=b<=180 else (None,None)
  except (ValueError,TypeError):return None,None
def merge(records,name):
 added=updated=0;errors=[];seen=set()
 for source,row,d in records:
  d=canonical(d);code=code_of(d)
  if not code:errors.append(f'{source}, linha {row}: sem código de armário');continue
  if norm(code) in seen:errors.append(f'{source}, linha {row}: código repetido no arquivo ({code})');continue
  seen.add(norm(code));item=Cabinet.query.filter_by(code=code).first()
  if item:
   old=dict(item.data or {});old.update({k:v for k,v in d.items() if v!=''});item.data=old;item.sources=list(dict.fromkeys((item.sources or [])+[source]));updated+=1
  else:db.session.add(Cabinet(code=code,data=d,sources=[source]));added+=1
 db.session.add(ImportLog(name=name,added=added,updated=updated,errors=errors[:300]));db.session.commit()
 return {'adicionados':added,'atualizados':updated,'avisos':errors[:300]}
def parse_file(f):
 filename=f.filename.lower();raw=f.read();records=[]
 if filename.endswith('.csv'):
  text=raw.decode('utf-8-sig',errors='replace');dialect=csv.Sniffer().sniff(text[:4096],delimiters=',;\t');rows=list(csv.reader(io.StringIO(text),dialect));heads=rows[0]
  for i,r in enumerate(rows[1:],2):records.append(('CSV',i,dict(zip(heads,r))))
 elif filename.endswith('.xlsx'):
  book=load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
  for sh in book:
   rows=list(sh.values)
   header=next((i for i,r in enumerate(rows[:15]) if any(norm(v) in ('ARMARIO','NUMERO DO ARMARIO') for v in r)),None)
   if header is None:continue
   heads=rows[header]
   for i,r in enumerate(rows[header+1:],header+2):records.append((sh.title,i,dict(zip(heads,r))))
 elif filename.endswith('.xls'):
  book=xlrd.open_workbook(file_contents=raw)
  for sh in book.sheets():
   rows=[sh.row_values(i) for i in range(sh.nrows)];header=next((i for i,r in enumerate(rows[:15]) if any(norm(v)=='ARMARIO' for v in r)),None)
   if header is None:continue
   for i,r in enumerate(rows[header+1:],header+2):records.append((sh.name,i,dict(zip(rows[header],r))))
 else:raise ValueError('Formato inválido')
 return records
def authorized():return bool(session.get('uid'))
@app.before_request
def protect():
 if request.endpoint in ('login','static') or request.path=='/health':return
 if not authorized():
  if request.path.startswith('/api/'):
   return jsonify(error='Login necessário'), 401
  return redirect('/login')
@app.route('/login',methods=['GET','POST'])
def login():
 if request.method=='POST':
  u=User.query.filter_by(username=request.form.get('username','')).first()
  if u and check_password_hash(u.password,request.form.get('password','')):session.clear();session['uid']=u.id;session['role']=u.role;return redirect('/')
  return render_template('login.html',error='Credenciais inválidas'),401
 return render_template('login.html')
@app.route('/logout',methods=['POST'])
def logout():session.clear();return redirect('/login')
@app.route('/')
def index():return render_template('index.html',role=session.get('role'))
@app.route('/health')
def health():return jsonify(status='ok')
@app.route('/api/records')
def records():
 result=[]
 for c in Cabinet.query.order_by(Cabinet.code).all():
  d=c.data or {};lat,lon=coords(d)
  result.append(dict(id=c.id,code=c.code,city=val(d,'CIDADE'),company=val(d,'EMPRESA'),supervisor=val(d,'SUPERVISOR VIVO','SUPERVISOR'),coordinator=val(d,'COORDENADOR VIVO','COORDENADOR'),address=val(d,'ENDEREÇO','ENDERECO'),lat=lat,lon=lon,data=d,sources=c.sources))
 return jsonify(result)
@app.route('/api/import',methods=['POST'])
def upload():
 if session.get('role')!='admin':return jsonify(error='Acesso restrito'),403
 f=request.files.get('file')
 if not f:return jsonify(error='Selecione um arquivo'),400
 try:return jsonify(merge(parse_file(f),f.filename))
 except Exception as e:db.session.rollback();return jsonify(error=str(e)),400
@app.route('/api/imports')
def imports():return jsonify([dict(name=x.name,added=x.added,updated=x.updated,errors=x.errors,date=x.date.isoformat()) for x in ImportLog.query.order_by(ImportLog.id.desc()).limit(10)])
with app.app_context():
 db.create_all()
 admin=os.environ.get('ADMIN_USER');password=os.environ.get('ADMIN_PASSWORD')
 if admin and password and not User.query.filter_by(username=admin).first():db.session.add(User(username=admin,password=generate_password_hash(password),role='admin'));db.session.commit()
 if not Cabinet.query.first():
  import pathlib
  seed=json.loads((pathlib.Path(__file__).parent/'seed.json').read_text(encoding='utf-8'))
  # BASE first, LIS adds fields absent from BASE, never replaces address/coordinates
  grouped={}
  for r in seed:
   code=r['key'];entry=grouped.setdefault(code,{'data':{},'sources':[]})
   for k,v in r['data'].items():
    if k not in entry['data'] or entry['data'][k] in ('',None):entry['data'][k]=v
   if r['sheet'] not in entry['sources']:entry['sources'].append(r['sheet'])
  for code,entry in grouped.items():db.session.add(Cabinet(code=code,**entry))
  db.session.commit()
if __name__=='__main__':app.run(debug=False)