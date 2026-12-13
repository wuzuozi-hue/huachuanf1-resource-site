"""Join sourced current and historical marks, keeping genuine research gaps explicit."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
def read(path):return json.loads(path.read_text(encoding='utf-8'))
def write(path,value):path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

def main():
    media=read(ROOT/'research/brand-media.json')
    index=read(ROOT/'public/data/index.json')
    visual_path=ROOT/'research/season-visual-v2.json'
    if visual_path.exists():
        visual=read(visual_path)
        asset=ROOT/'public'/visual['path'].lstrip('/')
        if hashlib.sha256(asset.read_bytes()).hexdigest()!=visual['sha256']:raise ValueError('Season concept visual changed since review')
        media['seasonVisual']={**visual,'url':visual['path'],'displayAllowed':True,'imageKind':'original-ai-concept-render','sourceUrl':'/downloads/season-visual-v2.json','fileSha256':visual['sha256']}
        write(ROOT/'public/downloads/season-visual-v2.json',visual)
    site_brand_path=ROOT/'research/f1-site-brand.json'
    if site_brand_path.exists():
        site_brand=read(site_brand_path)
        for item in (site_brand,site_brand.get('favicon')):
            if item and item.get('url'):
                item['fileSha256']=hashlib.sha256((ROOT/'public'/item['url'].lstrip('/')).read_bytes()).hexdigest()
        media['siteBrand']=site_brand
        media['sources']=[r for r in media.get('sources',[]) if r['id']!='official-f1-site-brand']+[{'id':'official-f1-site-brand','title':'Formula 1 official identity artwork','url':site_brand['sourceUrl'],'publisher':'Formula 1','accessed':site_brand['accessed']}]
    driver_path=ROOT/'research/driver-photos.json'
    if driver_path.exists():
        driver_media=read(driver_path)
        for key,value in driver_media.get('drivers',{}).items():
            media.setdefault('drivers',{}).setdefault(key,value)
        existing_sources={r['id']:r for r in media.get('sources',[])}
        existing_sources.update({r['id']:r for r in driver_media.get('sources',[])})
        media['sources']=list(existing_sources.values())
    # Parallel research batches publish only the exact visually accepted IDs.
    for group in ('modern','historic-a','historic-b','alternates'):
        batch_path=ROOT/f'research/driver-photos-{group}.json'
        review_path=ROOT/f'research/photo-batches/{group}-review.json'
        if not review_path.exists():review_path=ROOT/f'qa/photos-{group}/review-status.json'
        if not batch_path.exists() or not review_path.exists():continue
        batch=read(batch_path);review=read(review_path)
        accepted=set(review.get('acceptedDriverIds',review.get('safeForMerge',[])))
        revoked={key for key,item in batch.get('drivers',{}).items() if item.get('displayAllowed') is False or item.get('visualReviewStatus')=='rejected'}
        for key in revoked:
            if media.get('drivers',{}).get(key,{}).get('sourceManifest')==batch_path.name:
                del media['drivers'][key]
                media['sources']=[source for source in media.get('sources',[]) if source['id']!='driver-photo-'+key]
        for key in accepted:
            item=batch.get('drivers',{}).get(key)
            if not item or item.get('displayAllowed') is not True or not item.get('url'):raise ValueError('Accepted driver has no photograph: '+key)
            approved_hash=review.get('acceptedAssets',{}).get(key)
            if approved_hash and approved_hash!=item.get('fileSha256'):raise ValueError('Photo changed since visual review: '+key)
            path=ROOT/'public'/item['url'].lstrip('/')
            if hashlib.sha256(path.read_bytes()).hexdigest()!=item.get('fileSha256'):raise ValueError('Driver photo hash changed: '+key)
            if key not in media['drivers'] or media['drivers'][key].get('sourceManifest')==batch_path.name:
                media['drivers'][key]={**item,'sourceManifest':batch_path.name,'visualReviewStatus':'accepted'}
        source_ids={r['id'] for r in media.get('sources',[])}
        media.setdefault('sources',[]).extend(r for r in batch.get('sources',[]) if r['id'] not in source_ids and r['id'].removeprefix('driver-photo-') in accepted)
    champions=[e for e in index['drivers'] if e.get('championships',0)]
    photo_count=sum(bool(media['drivers'].get(e['id'],{}).get('url')) for e in index['drivers'])
    media['driverPhotoCoverage']={'expected':len(index['drivers']),'withPhoto':photo_count,'pending':len(index['drivers'])-photo_count,'championsExpected':len(champions),'championsWithPhoto':sum(bool(media['drivers'].get(e['id'],{}).get('url')) for e in champions)}
    photo_audit=[]
    reviews={}
    for group in ('modern','historic-a','historic-b'):
        path=ROOT/f'research/driver-photos-{group}.json'
        if not path.exists():continue
        batch=read(path)
        for gap in batch.get('coverage',{}).get('gaps',[]):
            if isinstance(gap,dict) and gap.get('id'):reviews[gap['id']]=gap
        for key,item in batch.get('drivers',{}).items():
            if item.get('displayAllowed') is False:reviews[key]={'id':key,'status':'candidate-rejected','reason':item.get('visualReviewReason') or item.get('rejectionReason') or item.get('visualReviewNote') or reviews.get(key,{}).get('reason') or 'Candidate does not establish the named driver; see batch visual review.','sourceUrl':item.get('sourceUrl')}
    for driver in index['drivers']:
        item=media['drivers'].get(driver['id'],{});gap=reviews.get(driver['id'],{})
        photo_audit.append({'id':driver['id'],'name':driver['name'],'status':'published' if item.get('url') else 'not-yet-confirmed','photoUrl':item.get('url'),'sourceUrl':item.get('sourceUrl') or gap.get('sourceUrl') or gap.get('article'),'licenseName':item.get('licenseName'),'reason':None if item.get('url') else gap.get('reason') or 'No person-identified, appropriately licensed photo confirmed in the checked image indices and candidate sources. This is not a claim that no photograph exists.','review':gap if not item.get('url') else None})
    audit={'asOf':'2026-10-22','expected':len(index['drivers']),'published':photo_count,'pending':len(index['drivers'])-photo_count,'scope':'All driver entities, including entered and test-only people. Image-index and candidate-source review, not an exhaustive search of every archive.','drivers':photo_audit}
    for folder in ('research','public/data','public/downloads'):write(ROOT/f'{folder}/driver-photo-coverage.json',audit)
    modern={e['id'] for e in index['constructors'] if any(y>=2000 for y in e['years'])}
    review_path=ROOT/'research/upstream/team-mark-review/review-queue.json'
    reviews={r['id']:r for r in read(review_path)} if review_path.exists() else {}
    for filename in ('historical-team-marks.json','additional-historical-team-marks.json'):
        historical_path=ROOT/'research'/filename
        if not historical_path.exists():continue
        history=read(historical_path)
        for key,value in history.get('teams',{}).items():
            if key not in modern or not media.get('teams',{}).get(key,{}).get('url'):
                media.setdefault('teams',{})[key]=value
        sources={r['id']:r for r in media.get('sources',[])}
        sources.update({r['id']:r for r in history.get('sources',[])})
        media['sources']=list(sources.values())
    for entity in index['constructors']:
        key=entity['id']
        if key not in media['teams']:
            media['teams'][key]={'sourceUrl':'https://github.com/f1db/f1db/releases/tag/v2026.17.0','creditLine':'F1DB constructor identity; no verified image located yet','creator':'历史标志尚待确认','licenseName':'No image reproduced','displayAllowed':False,'displayReason':'尚未找到可核验的真实标志或同期赛车图像。','displayPolicy':'archive-nameplate','imageKind':'archive-nameplate','researchStatus':'not-yet-located','caption':'仅使用完整名称档案铭牌，不把编辑绘制的识别牌称为真实队徽。'}
        item=media['teams'][key]
        if not item.get('url') and key in reviews:
            review=reviews[key]
            item['researchStatus']='checked-image-not-confirmed'
            item['researchReview']={'date':review['checkedAt'],'article':review['article'],'finding':review['reviewStatus'],'candidateFile':(review.get('page') or {}).get('pageimage'),'cache':'research/upstream/team-mark-review/review-queue.json','note':'已检查历史条目插图；缺失或身份不符的图不当作队徽发布。此结果不是断言从未存在队徽。'}
        item.setdefault('imageKind','logo' if item.get('url') else 'archive-nameplate')
        item.setdefault('licenseName',item.get('license') or 'Copyright and trademark retained; editorial identification')
        item.setdefault('creditLine',item.get('creator') or item.get('attribution') or '权利人及作者见原始出处')
        for asset in (item,item.get('brandBadge')):
            if not asset or not asset.get('url') or not asset.get('displayAllowed'):continue
            path=(ROOT/'public'/asset['url'].lstrip('/')).resolve()
            if not path.is_relative_to((ROOT/'public/media').resolve()):raise ValueError('Asset outside public media: '+key)
            if not path.is_file():raise FileNotFoundError(path)
            asset['fileSha256']=hashlib.sha256(path.read_bytes()).hexdigest()
            asset.setdefault('licenseName',asset.get('license') or 'Copyright and trademark retained; editorial identification')
            asset.setdefault('creditLine',asset.get('creator') or '原权利人，见原始出处')
    def covered(ids):
        items=[media['teams'][key] for key in ids]
        return {'expected':len(items),'genuineImage':sum(bool(x.get('url')) and x.get('displayAllowed') is True for x in items),'logosAndBadges':sum(bool(x.get('url')) and x.get('imageKind') in ('logo','badge') for x in items),'periodCarPhoto':sum(x.get('imageKind')=='period-car-photo' for x in items),'nameplatePending':sum(not x.get('url') for x in items)}
    old={e['id'] for e in index['constructors'] if e['years'] and not any(y>=2000 for y in e['years'])}
    media['teamMarkCoverage']={'modern':covered(modern),'historical':covered(old),'pending':[{'id':e['id'],'name':e['name'],'years':e['years'],'status':media['teams'][e['id']].get('researchStatus','not-yet-located')} for e in index['constructors'] if not media['teams'][e['id']].get('url')]}
    media['coverage']=[r for r in media.get('coverage',[]) if not media['teams'].get(r.get('id'),{}).get('displayAllowed')]
    write(ROOT/'research/brand-media.json',media)
    write(ROOT/'public/data/brand-media.json',media)
    print(json.dumps({k:v for k,v in media['teamMarkCoverage'].items() if k!='pending'}))

if __name__=='__main__':main()
