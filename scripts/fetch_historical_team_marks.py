"""Fetch documented historical constructor marks and explicitly labelled car photos.

No generated artwork. Original brands keep their rights; the metadata records
photograph licensing separately from underlying marks. No retries on 403/429.
Run: python scripts/fetch_historical_team_marks.py [--only id,id] [--offline]
"""
from __future__ import annotations
import argparse, concurrent.futures, hashlib, html, json, re, time, urllib.parse, urllib.request
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
ACCESSED='2026-10-18'
OUTPUT=ROOT/'research/historical-team-marks.json'
UA={'User-Agent':'Mozilla/5.0'}
# id: (exact source file, type, exact article identifying the constructor, era note)
FILES={
'lotus':('TeamLotus.jpg','logo','Team Lotus','文件描述为1960年代Team Lotus标志；不是2010或2012年同名车队。'),
'tyrrell':('Tyrrell.svg','logo','Tyrrell Racing','历史Tyrrell Racing识别标志；精确首次使用年份未核定。'),
'brabham':('Repco Brabham logo, 1963 BT6.jpg','badge','Brabham','1963年Brabham BT6实物徽标；标志照片，不是重绘。'),
'cooper':('Cooper car company.png','logo','Cooper Car Company','Cooper Car Company品牌标志；文件取得于2025年，标志首用年份未核定。'),
'brm':('BritishRacingMotorsLogo.png','logo','British Racing Motors','British Racing Motors历史品牌标志；非同缩写腕表或其他公司。'),
'vanwall':('Vanwall logo.jpg','logo','Vanwall','历史Vanwall条目识别标志；不绑定2020年代复兴赛车。'),
'matra':('Matra sports logo.svg','logo','Equipe Matra Sports','Matra Sports历史标志；不是Matra现代运输企业标志。'),
'ligier':('Ligier JS11 2008 Goodwood.jpg','period-car-photo','Ligier','1979年Ligier JS11的2008年历史活动照片；不是队徽，也未套用2017年车标。'),
'march':('March Engineering.png','logo','March Engineering','March Engineering历史识别标志；首用年份未核定。'),
'shadow':('UOP Shadow logo.png','logo','Shadow Racing Cars','UOP赞助时期Shadow标志；保留组合品牌和底层版权。'),
'surtees':('SurteesLogo.svg','logo','Surtees Racing Organisation','Surtees Racing Organisation历史标志。'),
'wolf':('WalterWolfRacing.png','logo','Walter Wolf Racing','Walter Wolf Racing历史标志；区别1976年Wolf-Williams实体。'),
'hesketh':('Hesketh "teddy bear" logo used in 1974 and 1975.jpg','badge','Hesketh Racing','文件说明为1974–1975年Hesketh熊图案实物照片；摄影许可与底层图案版权分开记录。'),
'ats-wheels':('ATS logo.gif','logo','ATS Wheels','德国ATS Wheels历史F1车队所属品牌；不是1963年意大利ATS车队。'),
'ats':('ATS Formula One.png','logo','Automobili Turismo e Sport','1963年意大利Automobili Turismo e Sport历史F1标志；不是德国ATS Wheels。'),
'osella':('Osella.svg','logo','Osella','Osella品牌识别标志；F1时期版本首用年份尚未核定。'),
'larrousse':('Larrousse logo.png','logo','Larrousse','历史Larrousse F1标志；与Lola作为制造商的记录分列。'),
'lola':('F1Lola1997.jpg','period-car-photo','Lola T97/30','1997年Lola T97/30实车档案照片；不是2024年重组品牌标志。'),
'simtek':('Simtek logo.svg','logo','Simtek','1994–1995年Simtek历史F1车队标志。'),
'pacific':('Pacific Racing logo.png','logo','Pacific Racing','Pacific Racing历史识别标志。'),
'footwork':('Footwork logo.png','logo','Footwork Arrows','1991–1996年Footwork Arrows实体标志；不是Arrows后期Orange组合标。'),
'onyx':('Onyx-Monteverdi ORE1B-1.jpg','period-car-photo','Onyx Grand Prix','1990年Onyx-Monteverdi ORE-1B实车照片；用于档案识别，不是队徽。'),
'eurobrun':('EurobrunER189 RaceHistoryOnTrack HH2011.jpg','period-car-photo','EuroBrun','EuroBrun ER189历史赛车，2011年活动照片；不是独立队徽。'),
'coloni':('Coloni 1989.jpg','period-car-photo','Scuderia Coloni','1989年Coloni F1赛车档案图；不借用后来GP2车队的新标志。'),
'zakspeed':('Zakspeed logo.png','logo','Zakspeed','Zakspeed历史识别标志；精确首用年份未核定。'),
'stewart':('Stewart logo.png','logo','Stewart Grand Prix','1997–1999年Stewart Grand Prix历史标志；不是Jaguar或Red Bull继承队标志。'),
'toleman':('Toleman badge, Race Retro Stoneleigh 2018.jpg','badge','Toleman','Toleman实物徽标，2018年Race Retro拍摄；摄影日期不是队标创立日期。'),
'ags':('Automobiles Gonfaronnaises Sportives (France) 1986-1981.png','logo','Automobiles Gonfaronnaises Sportives','AGS历史标志；原文件名年份存在疑似笔误，按F1DB绑定1986–1991参赛实体，不采用文件名错误作历史日期。'),
'fittipaldi':('Copersucar FD04 1976.jpg','period-car-photo','Fittipaldi Automotive','1976年Copersucar/Fittipaldi FD04实车档案图；不是队徽。'),
'gordini':('Gordini Type 16 (1952), Paris Motor Show 2018, IMG 0321.jpg','period-car-photo','Gordini Type 16','1952年Gordini Type 16实车，2018年巴黎车展拍摄；替代来源为现代Renault宣传册的字标，不把现代字标充作1950年代队标。'),
'connaught':('Connaught badge.jpg','badge','Connaught Engineering','Connaught实物徽标照片；现代摄影日期与1950年代赛车身份分列。'),
'eagle':('Anglo American Racers logo.svg','logo','All American Racers','Dan Gurney的Anglo American Racers/Eagle历史F1识别标志。'),
'penske':('John Watson Penske 55.jpg','period-car-photo','Penske PC4','1976年John Watson驾驶的Penske PC4赛车档案照；不是现代Team Penske队标。'),
'ensign':('Ensign team logo from the N180, Silverstone Classic, 2017.jpg','badge','Ensign Racing','Ensign N180实车上的历史队标；2017年Silverstone Classic拍摄。'),
'ram':('RAM 01.jpg','period-car-photo','RAM Racing','RAM 01历史赛车档案图；不是队徽。'),
'rial':('Rial racing logo.gif','logo','Rial Racing','1988–1989年Rial Racing历史车队标志。'),
'spirit':('Spirit 101 at Silverstone Classic 2011 (1).jpg','period-car-photo','Spirit Racing','Spirit 101历史赛车，2011年Silverstone Classic照片；不是队徽。'),
'kojima':('Kojima Engineering (Japan) 1976-1977.png','logo','Kojima Engineering','1976–1977年日本Kojima Engineering历史识别标志。'),
'life':('Life Engines Logo (from Vector).png','logo','Life Racing Engines','1990年Life Racing Engines历史识别标志。'),
'andrea-moda':('Andrea moda.png','logo','Andrea Moda Formula','1992年Andrea Moda Formula历史识别标志。'),
'forti':('Forti logo.png','logo','Forti','1995–1996年Forti F1车队识别标志。'),
'fondmetal':('1992 Andrea Chiesa Fondmetal.jpg','period-car-photo','Fondmetal','1992年Andrea Chiesa驾驶的Fondmetal赛车档案照；不是2022年品牌字标。'),
'dallara':('Dallara 191 front-right 2010 Pavilion Pit Stop.jpg','period-car-photo','Dallara F191','1991年Dallara F191实车，2010年拍摄；不是现代Dallara标志。'),
'afm':('AFM badge.jpg','badge','Alex von Falkenhausen Motorenbau','德国AFM实物车徽照片；不是同缩写的现代企业。'),
'alta':('Alta badge.jpg','badge','Alta Car and Engineering Company','Alta历史实物车徽照片。'),
'hwm':('HWM badge, Shelsey Walsh 2025.jpg','badge','Hersham and Walton Motors','Hersham and Walton Motors实物车徽，2025年拍摄；不是同缩写枪械或博物馆品牌。'),
'kurtis-kraft':('Kurtis Kraft car badge.jpg','badge','Kurtis Kraft','Kurtis Kraft历史实物车徽，2014年Goodwood拍摄；包含在F1锦标赛的Indy 500制造商。'),
'scarab':('Scarab badge.jpg','badge','Scarab (constructor)','Lance Reventlow的Scarab赛车制造商实物徽标，2018年拍摄。'),
'talbot-lago':('1951 Talbot-Lago - logo and hood ornament-15951952656 (cropped).jpg','badge','Talbot-Lago','1951年Talbot-Lago实车徽标/车头饰物照片；不是现代Talbot品牌。'),
'arrows':('Arrows Grand Prix logo.png','logo','Arrows Grand Prix International','应任务点名额外收录：Arrows延续至2002年，不属于全部参赛年份早于2000年的严格集合。'),
}
LOCAL={
'BritishRacingMotorsLogo.png':'https://upload.wikimedia.org/wikipedia/en/b/bd/BritishRacingMotorsLogo.png',
'UOP Shadow logo.png':'https://upload.wikimedia.org/wikipedia/en/c/c4/UOP_Shadow_logo.png',
'Vanwall logo.jpg':'https://upload.wikimedia.org/wikipedia/en/5/58/Vanwall_logo.jpg',
}

def fetch(url):
    # Refuse credentials and redirects to unrelated local resources.
    if not url.startswith('https://'):raise ValueError('Expected public HTTPS source')
    with urllib.request.urlopen(urllib.request.Request(url,headers=UA),timeout=18) as r:return r.read()

def clean(value):
    return re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]*>',' ',str(value or '')))).strip()

def infos(titles,host):
    out={};errors=[]
    for start in range(0,len(titles),15):
        part=titles[start:start+15]
        q={'action':'query','format':'json','titles':'|'.join('File:'+x for x in part),'prop':'imageinfo','iiprop':'url|extmetadata|size','iiurlwidth':320,'redirects':1}
        try:
            d=json.loads(fetch('https://'+host+'/w/api.php?'+urllib.parse.urlencode(q)))
            for p in d.get('query',{}).get('pages',{}).values():
                if p.get('imageinfo'):out[p['title'].removeprefix('File:').replace('_',' ')]=p['imageinfo'][0]
        except Exception as e:errors.append({'host':host,'files':part,'error':str(e)})
    return out,errors

def write(data):
    OUTPUT.parent.mkdir(parents=True,exist_ok=True)
    OUTPUT.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--only');parser.add_argument('--offline',action='store_true');args=parser.parse_args()
    index=json.loads((ROOT/'public/data/index.json').read_text(encoding='utf-8-sig'))
    entities={r['id']:r for r in index['constructors']}
    expected={r['id'] for r in index['constructors'] if r.get('years') and max(r['years'])<2000}
    old=json.loads(OUTPUT.read_text(encoding='utf-8')) if OUTPUT.exists() else {}
    out={'teams':old.get('teams',{}),'sources':[],'gaps':[],'coverage':{}}
    selected={k:v for k,v in FILES.items() if not args.only or k in args.only.split(',')}
    meta={};errors=[]
    pending={k:v for k,v in selected.items() if not (out['teams'].get(k,{}).get('fileName')==v[0] and out['teams'].get(k,{}).get('url') and (ROOT/'public'/out['teams'][k]['url'].lstrip('/')).is_file())}
    if not args.offline:
        meta,errors=infos([v[0] for v in pending.values()],'commons.wikimedia.org')
        missing=[v[0] for v in pending.values() if v[0].replace('_',' ') not in meta]
        if missing:
            extra,errs=infos(missing,'en.wikipedia.org');meta.update(extra);errors+=errs
    # Publish a valid incremental manifest even if an external server is blocked.
    out['coverage']={'asOf':ACCESSED,'expectedHistorical':len(expected),'networkErrors':errors,'status':'in-progress'}
    write(out)
    for ident,(title,kind,article,era_note) in selected.items():
        ent=entities[ident];existing=out['teams'].get(ident)
        if existing and existing.get('fileName')==title and (ROOT/'public'/existing.get('url','').lstrip('/')).is_file():continue
        info=meta.get(title.replace('_',' '))
        if not info and title in LOCAL:
            info={'url':LOCAL[title],'descriptionurl':'https://en.wikipedia.org/wiki/File:'+urllib.parse.quote(title.replace(' ','_')),'width':None,'height':None,'extmetadata':{}}
        if not info:continue
        m=info.get('extmetadata',{});val=lambda k:clean(m.get(k,{}).get('value',''))
        creator=val('Artist') or 'Unknown author / rights holder not identified on source metadata'
        lic=val('LicenseShortName') or 'Non-free historical logo; copyright reserved'
        source=info['descriptionurl'];raw_date=val('DateTimeOriginal')
        match=re.search(r'\b(?:18|19|20)\d{2}(?:-\d{2}(?:-\d{2})?)?',raw_date)
        ext='.svg' if title.lower().endswith('.svg') else '.png' if title.lower().endswith('.png') else '.gif' if title.lower().endswith('.gif') else '.jpg'
        if ident=='surtees':ext='.png' # Wikimedia requests using its standard raster preview for this SVG.
        target=ROOT/'public/media/teams-history'/(ident+ext);target.parent.mkdir(parents=True,exist_ok=True)
        remote=info['url'] if ext=='.svg' or max(info.get('width') or 0,info.get('height') or 0)<=400 else info.get('thumburl',info['url'])
        record={'constructorId':ident,'name':ent['name'],'url':'/media/teams-history/'+target.name,'imageKind':kind,'sourceUrl':source,'identitySourceUrl':'https://en.wikipedia.org/wiki/'+urllib.parse.quote(article.replace(' ','_')),'fileName':title,'remoteUrl':remote,'date':match.group(0) if match else None,'dateRaw':raw_date or None,'dateMeaning':'来源记录的文件/拍摄日期；不是车队成立日或标志首用日。','era':{'constructorFrom':min(ent['years']),'constructorTo':max(ent['years']),'note':era_note,'markFirstUse':None,'markLastUse':None},'caption':era_note,'sourceCaption':val('ImageDescription')[:360],'creator':creator,'licenseName':lic,'licenseUrl':val('LicenseUrl') or None,'license':'来源文件页标注：'+lic+'；底层品牌与商标权利保留，仅作历史档案的小尺寸身份识别。','rights':{'fileLicenseAsReported':lic,'fileLicenseUrl':val('LicenseUrl') or None,'underlyingMarkRights':'品牌标识版权及商标仍归各权利人；摄影者上传许可不等于对底层商标授权。','permissionScope':'small editorial historical identification; no endorsement asserted','sourceCredit':val('Credit'),'copyrightedAsReported':val('Copyrighted'),'categoriesAsReported':val('Categories')},'rightsStatus':'source-license-and-reserved-trademark','creditLine':creator+' · '+title+' · '+lic,'attribution':creator,'attributionRequired':True,'displayAllowed':True,'displayPolicy':'small-historical-identification-with-credit','accessed':ACCESSED,'displayReviewed':ACCESSED,'sourceWidth':info.get('width'),'sourceHeight':info.get('height'),'modifications':['Original source artwork; downloaded thumbnail where available. No AI generation or manual reconstruction.']}
        if 'Deletion requests' in val('Categories'):
            record['rights']['sourceDeletionDiscussion']=True
            record['rightsStatus']='copyright-reserved-identification-with-source-discussion'
            record['license']+=' 原文件有删除讨论；不将摄影层许可扩张为底层标志的开放版权许可。'
        try:
            time.sleep(0.6)
            blob=fetch(remote)
            if blob[:100].lstrip().startswith((b'<!DOCTYPE html',b'<html')):raise ValueError('Server returned HTML instead of an image')
            target.write_bytes(blob);record['fileSha256']=hashlib.sha256(blob).hexdigest();record['bytes']=len(blob)
            if ext!='.svg':
                from PIL import Image
                with Image.open(target) as im:record['width'],record['height']=im.size
            else:record['width'],record['height']=info.get('width'),info.get('height')
            out['teams'][ident]=record
            print('SAVED',ident,kind,len(blob),flush=True)
        except Exception as e:
            errors.append({'id':ident,'sourceUrl':source,'remoteUrl':remote,'error':str(e)});print('UNAVAILABLE',ident,str(e),flush=True)
        out['coverage']['networkErrors']=errors;write(out)
    for ident in sorted(expected-set(out['teams'])):
        ent=entities[ident]
        out['gaps'].append({'id':ident,'name':ent['name'],'years':ent['years'],'status':'not-yet-verified','reason':'尚未核实可绑定本实体的真实历史标志/车徽/时期赛车图；不表示该队没有正式标志。','candidateSourceUrl':'https://en.wikipedia.org/wiki/'+urllib.parse.quote(FILES[ident][2].replace(' ','_')) if ident in FILES else None})
    for ident,item in out['teams'].items():out['sources'].append({'id':'historical-mark-'+ident,'title':item['fileName'],'url':item['sourceUrl'],'publisher':'Wikimedia / credited source','accessed':ACCESSED})
    out['teams']=dict(sorted(out['teams'].items()))
    out['coverage'].update({'status':'partial-verified-media','availableHistorical':len(expected&set(out['teams'])),'availableTotal':len(out['teams']),'remainingHistorical':len(expected-set(out['teams'])),'extraIds':sorted(set(out['teams'])-expected),'countsByImageKind':{kind:sum(r['imageKind']==kind for r in out['teams'].values()) for kind in ('logo','badge','period-car-photo')},'policy':'历史构造商身份按固定F1DB ID绑定；不以继承队现用队标代替；赛车照片与徽标分开标注。'})
    write(out);print(json.dumps(out['coverage'],ensure_ascii=True),flush=True)

if __name__=='__main__':main()
