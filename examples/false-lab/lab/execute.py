"""Offline typed fixtures. Run one pinned version in a fresh interpreter. No generated code."""
from pathlib import Path
import itertools,json,hashlib,sys,os,re,socket,math,warnings
BASE=Path(__file__).resolve().parent
def read(f):return json.loads(f.read_bytes())
def slug(x):return dict(true=True,false=False,null=None).get(x,int(x)if re.fullmatch('-?[0-9]{1,4}',x)else x)
class Outside(Exception):pass
def need(test):
    if not test:raise Outside()
def invoke(mod,key,args):
    need(type(args)is list and all(type(v)is str and len(v)<=52 for v in args)and len(args)<=5)
    def dec(v):need(bool(re.fullmatch(r'-?[0-9]{1,7}(\.[0-9]{1,7})?',v)));return float(v)
    def whole(v):need(bool(re.fullmatch(r'-?[0-9]{1,6}',v)));return int(v)
    try:
        if key=='boltons-3':
            sep,*words=args
            need(len(words)>=1 and len(sep)<=2 and all(re.fullmatch('[a-zA-Z0-9]+',s)for s in words))
            return mod.args2sh(words,sep=sep)
        if key=='iterutils-2':
            a,b,c=args;x,y,z=map(dec,[a,b,c]);need(max(map(abs,[x,y,z]))<=64)
            vals=list(itertools.islice(mod.xfrange(x,y,step=z),13))
            if len(vals)>12:return 'more than 12'
            return ','.join(format(v,'.8g')for v in vals)
        if key=='humanize-23':
            a,b,c=args;x=dec(a);p=whole(c);need(1e-5<=abs(x)<=9999999 and 0<=p<=6 and re.fullmatch(r'[A-Za-z]{0,4}',b))
            return mod.metric(x,b,p)
        if key=='semver-20':
            k,v=args;need(re.fullmatch('[a-z]{1,15}',k));val=slug(v)
            current=mod.Version.parse('1.2.3')
            try:return str(current.replace(**{k:val}))
            except TypeError as err:
                if k not in current.to_dict():return 'unknown field'
                try:mod.Version(**{**current.to_dict(),k:val})
                except TypeError as exc:
                    return 'same type error' if str(exc)==str(err)else 'other type error'
                except Exception:pass
                return 'other type error'
        if key=='semver-25':
            a,m,b,n=args;m,n=whole(m),whole(n)
            need(1<=m<=6000 and 1<=n<=6000 and all(re.fullmatch('[0-9a-zA-Z-]',w)for w in (a,b)))
            return str(mod.Version(1,2,3,prerelease=a*m).compare(mod.Version(1,2,3,prerelease=b*n)))
        if key=='slugify-10':
            txt,ln,sp=args
            need(re.fullmatch('[a-zA-Z0-9 ._-]{1,48}',txt)and len(ln)<=7 and len(sp)<=4)
            return mod.slugify(txt,max_length=slug(ln),separator=slug(sp))
        if key=='tabulate-16':
            fmt,first,second,align=args
            need(fmt in ('asciidoc','plain','github','simple','grid')and align in ('left','right','center') and all(re.fullmatch('[A-Za-z0-9 ]{1,14}',v)for v in [first,second]))
            data=mod.tabulate([[first],[second]],tablefmt=fmt,stralign=align,disable_numparse=True)
            return json.dumps(data.splitlines(),ensure_ascii=True,separators=(',',':'))
        if key=='tabulate-47':
            v,w,p=args;w=whole(w);need(1<=w<=20 and p in ['yes','no']and re.fullmatch('[A-Za-z0-9 ._-]{1,36}',v))
            out=mod.tabulate([[v]],tablefmt='plain',maxcolwidths=[w],disable_numparse=(p=='no'))
            return '|'.join(z.strip() for z in out.splitlines())
        raise Outside()
    except (ValueError,TypeError,OverflowError,ZeroDivisionError,AttributeError)as exc:
        if len(args)!={'boltons-3':len(args),'iterutils-2':3,'humanize-23':3,'semver-20':2,'semver-25':4,'slugify-10':3,'tabulate-16':4,'tabulate-47':3}[key]:raise Outside()
        return type(exc).__name__
def stop(*a,**kw):raise RuntimeError('No external connection')
if __name__=='__main__':
    socket.create_connection=socket.socket.connect=socket.socket.connect_ex=stop
    key,side=sys.argv[1:3]
    manifest=read(BASE/'pins.json')[key][side];folder=BASE.parent/'pins'/key/side
    for rel,h in manifest['files'].items():
        assert hashlib.sha256((folder/rel).read_bytes()).hexdigest()==h
    sys.path[:0]=[str(folder),str(folder/'src'),str(BASE.parent/'modules')]
    sys.set_int_max_str_digits(4300)
    warnings.simplefilter('ignore')
    if key.startswith('boltons'):import boltons.strutils as target
    elif key.startswith('iterutils'):import boltons.iterutils as target
    elif key.startswith('humanize'):
        # A source snapshot has no installed distribution record. Load only the actual module and its relative imports.
        from types import ModuleType
        pkg=ModuleType('humanize');pkg.__path__=[str(folder/'src/humanize')];sys.modules['humanize']=pkg
        import humanize.number as target
    elif key.startswith('semver'):import semver.version as target
    elif key.startswith('slugify'):import slugify as target
    else:import tabulate as target
    assert Path(target.__file__).resolve().is_relative_to(folder.resolve())
    ans=[]
    for args in json.load(sys.stdin):
        try:ans.append(dict(valid=True,value=invoke(target,key,args)))
        except Outside:ans.append(dict(valid=False,value='outside interface'))
    print(json.dumps(ans,ensure_ascii=True))
