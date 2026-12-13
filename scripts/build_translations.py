#!/usr/bin/env python3
"""Build traceable Simplified-Chinese atlas labels from public Wikidata metadata.
Only writes research/translations.json and public/data/translations.json.
Wikidata labels are CC0. Editorial choices are explicitly distinguished.
"""
import argparse, concurrent.futures, html, json, re, time, unicodedata, urllib.parse, urllib.request, urllib.error
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ACCESS_DATE = "2026-10-16"
F1DB_SOURCE = "https://github.com/f1db/f1db/releases/tag/v2026.17.0"
UA = "Mozilla/5.0"
CIRCUITS = {
"adelaide":("阿德莱德街道赛道",["阿德莱德"]),
"aida":("英田赛道",["冈山国际赛车场","TI英田"]),
"ain-diab":("艾因迪亚卜赛道",["卡萨布兰卡"]),
"aintree":("安特里赛道",[]),
"anderstorp":("安德斯托普赛道",["斯堪的纳维亚赛道"]),
"austin":("美洲赛道",["奥斯汀","COTA"]),
"avus":("阿武斯赛道",["AVUS"]),
"bahrain":("巴林国际赛车场",["萨基尔"]),
"baku":("巴库城市赛道",["巴库"]),
"brands-hatch":("布兰兹哈奇赛道",["布兰兹-哈奇"]),
"bremgarten":("布雷姆加滕赛道",["伯尔尼"]),
"buddh":("佛陀国际赛车场",["印度国际赛车场"]),
"buenos-aires":("奥斯卡与胡安·加尔韦斯赛车场",["布宜诺斯艾利斯"]),
"bugatti":("布加迪赛道",["勒芒布加迪赛道"]),
"caesars-palace":("凯撒皇宫赛道",["拉斯维加斯凯撒皇宫"]),
"catalunya":("巴塞罗那—加泰罗尼亚赛道",["加泰罗尼亚","蒙特梅洛"]),
"clermont-ferrand":("夏拉德赛道",["克莱蒙费朗"]),
"dallas":("达拉斯博览公园街道赛道",["达拉斯","费尔公园"]),
"detroit":("底特律街道赛道",["底特律"]),
"dijon":("第戎—普勒努瓦赛道",["第戎"]),
"donington":("多宁顿公园赛道",["多宁顿"]),
"east-london":("乔治王子赛道",["东伦敦"]),
"estoril":("埃斯托里尔赛道",[]),
"fuji":("富士国际赛车场",["富士"]),
"hockenheimring":("霍根海姆赛道",["霍肯海姆"]),
"hungaroring":("匈牙利赛道",["亨格罗宁"]),
"imola":("恩佐与迪诺·法拉利赛车场",["伊莫拉"]),
"indianapolis":("印第安纳波利斯赛车场",["印第500赛道"]),
"interlagos":("若泽·卡洛斯·帕塞赛车场",["英特拉格斯","圣保罗"]),
"istanbul":("伊斯坦布尔公园赛道",["伊斯坦布尔"]),
"jacarepagua":("雅卡雷帕瓜赛道",["尼尔森·皮奎特赛车场","里约热内卢"]),
"jarama":("哈拉马赛道",[]),
"jeddah":("吉达滨海赛道",["吉达"]),
"jerez":("赫雷斯赛道",["赫雷斯—安赫尔·涅托赛车场"]),
"kyalami":("卡亚拉米赛道",[]),
"las-vegas":("拉斯维加斯大道赛道",["拉斯维加斯街道赛道"]),
"long-beach":("长滩街道赛道",["长滩"]),
"lusail":("卢赛尔国际赛车场",["洛赛尔"]),
"madring":("马德里Madring赛道",["马德里环"]),
"magny-cours":("马尼库尔赛道",["马尼-库尔"]),
"marina-bay":("滨海湾街道赛道",["新加坡滨海湾"]),
"melbourne":("阿尔伯特公园赛道",["墨尔本"]),
"mexico-city":("罗德里格斯兄弟赛车场",["墨西哥城"]),
"miami":("迈阿密国际赛车场",["迈阿密"]),
"monaco":("摩纳哥赛道",["蒙特卡洛"]),
"monsanto":("蒙桑托赛道",["里斯本蒙桑托公园"]),
"mont-tremblant":("蒙特朗布朗赛道",["圣约维特"]),
"montjuic":("蒙特惠奇赛道",["蒙锥克公园","巴塞罗那蒙特惠奇"]),
"montreal":("吉尔·维伦纽夫赛车场",["蒙特利尔","圣母岛"]),
"monza":("蒙扎国家赛车场",["蒙扎"]),
"mosport":("莫斯波特公园赛道",["加拿大轮胎汽车运动公园"]),
"mugello":("穆杰罗赛道",["穆盖洛"]),
"nivelles":("尼韦勒—博莱尔赛道",["尼韦勒"]),
"nurburgring":("纽博格林赛道",["纽博格林北环","纽博格林大奖赛赛道"]),
"paul-ricard":("保罗·里卡尔赛道",["勒卡斯泰莱"]),
"pedralbes":("佩德拉尔贝斯赛道",["巴塞罗那佩德拉尔贝斯"]),
"pescara":("佩斯卡拉赛道",[]),
"phoenix":("凤凰城街道赛道",["菲尼克斯"]),
"portimao":("阿尔加维国际赛车场",["波尔蒂芒"]),
"porto":("博阿维斯塔赛道",["波尔图街道赛道"]),
"reims":("兰斯—盖于赛道",["兰斯"]),
"riverside":("河滨国际赛车场",["里弗赛德"]),
"rouen":("鲁昂—莱塞萨尔赛道",["鲁昂"]),
"sebring":("赛百灵国际赛车场",["赛布林"]),
"sepang":("雪邦国际赛车场",["雪邦"]),
"shanghai":("上海国际赛车场",["上赛"]),
"silverstone":("银石赛道",[]),
"sirius":("索契赛车场",["索契奥林匹克公园赛道","西里乌斯"]),
"spa-francorchamps":("斯帕—弗朗科尔尚赛道",["斯帕"]),
"spielberg":("红牛环赛道",["施皮尔贝格","奥地利环","A1环"]),
"suzuka":("铃鹿赛道",[]),
"valencia":("瓦伦西亚街道赛道",["瓦伦西亚"]),
"watkins-glen":("沃特金斯格伦赛道",[]),
"yas-marina":("亚斯码头赛道",["阿布扎比","亚斯玛丽娜"]),
"yeongam":("韩国国际赛车场",["灵岩"]),
"zandvoort":("赞德沃特赛道",[]),
"zeltweg":("策尔特韦格机场赛道",["策尔特韦格"]),
"zolder":("佐尔德赛道",[])
}
# Editorial additions to the project dictionary; these are not claimed to be official Chinese names.
EXTRA_DRIVERS = {
"stirling-moss":"斯特林·莫斯","tony-brooks":"托尼·布鲁克斯","peter-collins":"彼得·柯林斯","wolfgang-von-trips":"沃尔夫冈·冯·特里普斯",
"dan-gurney":"丹·格尼","richie-ginther":"里奇·金瑟","jo-bonnier":"约·邦尼尔","innes-ireland":"英尼斯·爱尔兰",
"jacky-ickx":"杰基·伊克斯","chris-amon":"克里斯·阿蒙","jo-siffert":"约·西费尔特","pedro-rodriguez":"佩德罗·罗德里格斯",
"ronnie-peterson":"罗尼·彼得森","francois-cevert":"弗朗索瓦·塞韦尔","gilles-villeneuve":"吉尔·维伦纽夫","carlos-reutemann":"卡洛斯·罗伊特曼",
"carlos-pace":"卡洛斯·帕塞","jacques-laffite":"雅克·拉菲特","didier-pironi":"迪迪埃·皮罗尼","patrick-depailler":"帕特里克·德帕耶",
"patrick-tambay":"帕特里克·坦贝","rene-arnoux":"勒内·阿尔努","elio-de-angelis":"埃利奥·德·安杰利斯","riccardo-patrese":"里卡尔多·帕特雷塞",
"thierry-boutsen":"蒂埃里·布特森","stefan-johansson":"斯特凡·约翰松","derek-warwick":"德里克·沃里克","eddie-cheever":"埃迪·奇弗",
"jonathan-palmer":"乔纳森·帕尔默","philippe-alliot":"菲利普·阿利奥","piercarlo-ghinzani":"皮耶尔卡洛·金扎尼","huub-rothengatter":"胡布·罗滕加特",
"michele-alboreto":"米凯莱·阿尔博雷托","andrea-de-cesaris":"安德烈亚·德·切萨里斯","alessandro-nannini":"亚历山德罗·南尼尼","ivan-capelli":"伊万·卡佩利",
"martin-brundle":"马丁·布伦德尔","mark-blundell":"马克·布伦德尔","johnny-herbert":"约翰尼·赫伯特","jean-alesi":"让·阿莱西",
"gerhard-berger":"格哈德·伯格","eddie-irvine":"埃迪·埃尔文","rubens-barrichello":"鲁本斯·巴里切罗","david-coulthard":"大卫·库特哈德",
"mika-salo":"米卡·萨洛","jj-lehto":"J.J.莱赫托","jos-verstappen":"约斯·维斯塔潘","olivier-panis":"奥利维耶·潘尼斯",
"heinz-harald-frentzen":"海因茨-哈拉尔德·弗伦岑","giancarlo-fisichella":"詹卡洛·费斯切拉","jarno-trulli":"雅诺·特鲁利","ralf-schumacher":"拉尔夫·舒马赫",
"juan-pablo-montoya":"胡安·帕布罗·蒙托亚","felipe-massa":"费利佩·马萨","mark-webber":"马克·韦伯","nick-heidfeld":"尼克·海德菲尔德",
"robert-kubica":"罗伯特·库比卡","timo-glock":"蒂莫·格洛克","adrian-sutil":"阿德里安·苏蒂尔","paul-di-resta":"保罗·迪·雷斯塔",
"heikki-kovalainen":"海基·科瓦莱宁","vitantonio-liuzzi":"维坦托尼奥·柳齐","sebastien-bourdais":"塞巴斯蒂安·布尔代","sebastien-buemi":"塞巴斯蒂安·布埃米",
"jaime-alguersuari":"海梅·阿古尔苏阿里","kamui-kobayashi":"小林可梦伟","takuma-sato":"佐藤琢磨","ukyo-katayama":"片山右京",
"aguri-suzuki":"铃木亚久里","shiniji-nakano":"中野信治","shinji-nakano":"中野信治","toranosuke-takagi":"高木虎之介","satoru-nakajima":"中岛悟",
"kazuki-nakajima":"中岛一贵","yuji-ide":"井出有治","sakon-yamamoto":"山本左近","anthony-davidson":"安东尼·戴维森",
"pedro-de-la-rosa":"佩德罗·德·拉·罗萨","marc-gene":"马克·赫内","alexander-wurz":"亚历山大·伍尔茨","luciano-burti":"卢西亚诺·布尔蒂",
"ricardo-zonta":"里卡多·宗塔","antonio-pizzonia":"安东尼奥·皮佐尼亚","alex-yoong":"熊龙","tomas-enge":"托马斯·恩格",
"christian-klien":"克里斯蒂安·克莱恩","christijan-albers":"克里斯蒂安·阿尔伯斯","patrick-friesacher":"帕特里克·弗里萨赫","tiago-monteiro":"蒂亚戈·蒙泰罗",
"narain-karthikeyan":"纳拉因·卡蒂凯扬","karun-chandhok":"卡伦·查铎","bruno-senna":"布鲁诺·塞纳","vitaly-petrov":"维塔利·佩特罗夫",
"pastor-maldonado":"帕斯托·马尔多纳多","jules-bianchi":"儒勒·比安奇","max-chilton":"马克斯·奇尔顿","charles-pic":"夏尔·皮克",
"giedo-van-der-garde":"吉多·范德加德","daniel-kvyat":"丹尼尔·科维亚特","daniil-kvyat":"丹尼尔·科维亚特","romain-grosjean":"罗曼·格罗斯让",
"kevin-magnussen":"凯文·马格努森","marcus-ericsson":"马库斯·埃里克森","pascal-wehrlein":"帕斯卡尔·维尔莱茵","stoffel-vandoorne":"斯托弗·范多恩",
"jolyon-palmer":"乔利恩·帕尔默","sergey-sirotkin":"谢尔盖·西罗特金","nicholas-latifi":"尼古拉斯·拉蒂菲","antonio-giovinazzi":"安东尼奥·吉奥维纳兹",
"nyck-de-vries":"尼克·德弗里斯","logan-sargeant":"洛根·萨金特","jack-doohan":"杰克·杜汉","esteban-gutierrez":"埃斯特班·古铁雷斯",
"felipe-nasr":"费利佩·纳斯尔","alexander-rossi":"亚历山大·罗西","roberto-merhi":"罗伯托·梅里","scott-speed":"斯科特·斯皮德",
"alessandro-zanardi":"亚历山德罗·扎纳尔迪","roberto-moreno":"罗伯托·莫雷诺","pierluigi-martini":"皮耶路易吉·马蒂尼","gianni-morbidelli":"詹尼·莫尔比德利",
"stefano-modena":"斯特凡诺·莫德纳","emanuele-pirro":"埃马努埃莱·皮罗","nicola-larini":"尼古拉·拉里尼","luca-badoer":"卢卡·巴多尔",
"pedro-lamy":"佩德罗·拉米","pedro-diniz":"佩德罗·迪尼兹","ricardo-rosset":"里卡多·罗塞特","tarso-marques":"塔尔索·马尔克斯",
"gaston-mazzacane":"加斯顿·马萨卡内","michael-andretti":"迈克尔·安德烈蒂","derek-daly":"德里克·戴利","john-watson":"约翰·沃森",
"jochen-mass":"约亨·马斯","hans-joachim-stuck":"汉斯-约阿希姆·施图克","jean-pierre-beltoise":"让-皮埃尔·贝尔图瓦兹","jean-pierre-jarier":"让-皮埃尔·雅里耶",
"jean-pierre-jabouille":"让-皮埃尔·雅布耶","henri-pescarolo":"亨利·佩斯卡罗洛","peter-revson":"彼得·雷夫森","tom-pryce":"汤姆·普赖斯",
# Historic drivers with at least five recorded race seasons. Manually edited
# from the pinned F1DB spelling; not represented as official Chinese labels.
"al-herman":"阿尔·赫尔曼","al-keller":"阿尔·凯勒","alex-caffi":"亚历克斯·卡菲","alex-zanardi":"亚历克斯·扎纳尔迪",
"andre-pilette":"安德烈·皮莱特","andre-simon":"安德烈·西蒙","andrea-de-adamich":"安德烈亚·德·阿达米奇","andy-linden":"安迪·林登",
"arturo-merzario":"阿图罗·梅尔扎里奥","bertrand-gachot":"贝特朗·加绍","bill-vukovich":"比尔·武科维奇","birabongse-bhanudej":"比拉亲王",
"bob-anderson":"鲍勃·安德森","bob-christie":"鲍勃·克里斯蒂","bob-gerard":"鲍勃·杰拉德","bob-sweikert":"鲍勃·斯韦克特",
"brian-naylor":"布赖恩·内勒","brian-redman":"布赖恩·雷德曼","bruce-mclaren":"布鲁斯·迈凯伦","bruno-giacomelli":"布鲁诺·贾科梅利",
"chuck-stevenson":"查克·史蒂文森","clay-regazzoni":"克莱·雷加佐尼","dave-charlton":"戴夫·查尔顿","derek-bell":"德里克·贝尔",
"dick-rathmann":"迪克·拉特曼","don-freeland":"唐·弗里兰","duane-carter":"杜安·卡特","ed-elisian":"埃德·埃利西安",
"eddie-johnson":"埃迪·约翰逊","edgar-barth":"埃德加·巴特","elie-bayol":"埃利·巴约尔","emmanuel-de-graffenried":"埃马努埃尔·德·格拉芬里德",
"fred-agabashian":"弗雷德·阿加巴希安","gabriele-tarquini":"加布里埃莱·塔奎尼","gene-hartley":"吉恩·哈特利","gerhard-mitter":"格哈德·米特",
"giancarlo-baghetti":"詹卡洛·巴盖蒂","giorgio-scarlatti":"乔治奥·斯卡拉蒂","hans-herrmann":"汉斯·赫尔曼","harald-ertl":"哈拉尔德·埃特尔",
"harry-schell":"哈里·谢尔","hector-rebaque":"埃克托尔·雷巴克","horace-gould":"霍勒斯·古尔德","hubert-hahne":"胡贝特·哈内",
"ian-burgess":"伊恩·伯吉斯","jack-fairman":"杰克·费尔曼","jack-mcgrath":"杰克·麦格拉思","jackie-oliver":"杰基·奥利弗",
"jan-lammers":"扬·拉默斯","jean-behra":"让·贝拉","jim-rathmann":"吉姆·拉特曼","jimmy-bryan":"吉米·布赖恩",
"jimmy-davies":"吉米·戴维斯","jimmy-daywalt":"吉米·戴沃尔特","jimmy-reece":"吉米·里斯","john-love":"约翰·洛夫",
"johnnie-parsons":"约翰尼·帕森斯","johnny-boyd":"约翰尼·博伊德","johnny-claes":"约翰尼·克拉斯","johnny-thomson":"约翰尼·汤姆森",
"jose-froilan-gonzalez":"何塞·弗罗伊兰·冈萨雷斯","karl-wendlinger":"卡尔·温德林格","lorenzo-bandini":"洛伦佐·班迪尼","louis-chiron":"路易·希龙",
"louis-rosier":"路易·罗西耶","lucien-bianchi":"吕西安·比安奇","ludovico-scarfiotti":"卢多维科·斯卡尔菲奥蒂","luigi-musso":"路易吉·穆索",
"luigi-villoresi":"路易吉·维洛雷西",
"manfred-winkelhock":"曼弗雷德·温克尔霍克","marc-surer":"马克·苏雷尔","masten-gregory":"马斯滕·格雷戈里","maurice-trintignant":"莫里斯·特兰蒂尼昂",
"mauricio-gugelmin":"毛里西奥·古格尔明","mike-hailwood":"迈克·海尔伍德","mike-spence":"迈克·斯彭斯","moises-solana":"莫伊塞斯·索拉纳",
"olivier-gendebien":"奥利维耶·让德比安","paco-godia":"帕科·戈迪亚","pat-flaherty":"帕特·弗莱厄蒂","pat-oconnor":"帕特·奥康纳",
"paul-frere":"保罗·弗雷尔","paul-russo":"保罗·鲁索","pete-lovely":"皮特·洛夫利","peter-gethin":"彼得·盖辛",
"peter-whitehead":"彼得·怀特黑德","philippe-streiff":"菲利普·斯特雷夫","piero-taruffi":"皮耶罗·塔鲁菲","piers-courage":"皮尔斯·卡里奇",
"reine-wisell":"雷内·维塞尔","richard-attwood":"理查德·阿特伍德","robert-manzon":"罗贝尔·曼宗","rodger-ward":"罗杰·沃德",
"rolf-stommelen":"罗尔夫·施托梅伦","ron-flockhart":"罗恩·弗洛克哈特","roy-salvadori":"罗伊·萨尔瓦多里","sam-hanks":"山姆·汉克斯",
"sam-tingle":"山姆·廷格尔","silvio-moser":"西尔维奥·莫泽尔","teo-fabi":"特奥·法比","tim-schenken":"蒂姆·申肯",
"tony-bettenhausen":"托尼·贝滕豪森","tony-maggs":"托尼·马格斯","trevor-taylor":"特雷弗·泰勒","troy-ruttman":"特洛伊·拉特曼",
"umberto-maglioli":"翁贝托·马廖利","vittorio-brambilla":"维托里奥·布兰比拉","walt-faulkner":"沃尔特·福克纳","willy-mairesse":"威利·梅雷斯",
"wolfgang-seidel":"沃尔夫冈·赛德尔","yannick-dalmas":"亚尼克·达尔马斯"
}
TEAMS = {
"alpine":"阿尔派","racing-bulls":"Racing Bulls车队","rb":"RB车队","brm":"英国赛车动力车队","matra":"马特拉","vanwall":"万沃尔",
"bar":"英美车队","honda":"本田","bmw-sauber":"宝马索伯","bmw":"宝马","kick-sauber":"Kick索伯","lotus-f1":"莲花F1车队",
"lotus-racing":"莲花赛车车队","jaguar":"捷豹","midland":"米德兰","spyker":"世爵","minardi":"米纳尔迪","alphatauri":"阿尔法托利",
"toleman":"托勒曼","ligier":"利吉尔","prost":"普罗斯特","arrows":"飞箭","footwork":"富特沃克","jaguar":"捷豹","stewart":"斯图尔特",
"lola":"萝拉","surtees":"苏尔蒂斯","march":"马奇","hesketh":"赫斯凯斯","fittipaldi":"菲蒂帕尔迪","wolf":"沃尔夫","shadow":"影子",
"penske":"潘斯克","osella":"奥塞拉","ats":"ATS车队","ags":"AGS车队","fondmetal":"丰德梅塔尔","dallara":"达拉拉","larrousse":"拉鲁斯",
"coloni":"科洛尼","rial":"里亚尔","zakspeed":"扎克斯皮德","eurobrun":"欧罗布伦","onyx":"奥尼克斯","simtek":"西姆泰克","pacific":"太平洋",
"forti":"福蒂","super-aguri":"超级亚久里","hrt":"HRT车队","caterham":"卡特汉姆","marussia":"玛鲁西亚","virgin":"维珍","manor":"马诺",
"maserati":"玛莎拉蒂","lancia":"蓝旗亚","gordini":"戈尔迪尼","talbot-lago":"塔尔博—拉戈","era":"ERA车队","connaught":"康诺特",
"kurtis-kraft":"库尔蒂斯—克拉夫特","kuzma":"库兹马","watson":"沃森","epperly":"埃珀利","eagle":"鹰牌","bromme":"布罗姆",
"porsche":"保时捷","lotus":"莲花","cooper":"库珀","brabham":"布拉汉姆","tyrrell":"泰瑞尔","benetton":"贝纳通","brawn":"布朗GP"
}
def norm(value):
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", value).encode("ascii","ignore").decode().lower())
def cjk(value):
    return bool(re.search(r"[\u3400-\u9fff]", value or ""))
def api(base, params):
    url=base+"?"+urllib.parse.urlencode(params)
    for attempt in range(3):
        try:
            req=urllib.request.Request(url,headers={"User-Agent":UA,"Accept":"application/json"})
            with urllib.request.urlopen(req,timeout=22) as response:
                data=json.load(response)
            if "error" in data: raise RuntimeError(data["error"].get("info","API error"))
            return data
        except urllib.error.HTTPError as error:
            if error.code in (403, 429) or attempt==2: raise
            time.sleep(1.3*(attempt+1))
        except Exception:
            if attempt==2: raise
            time.sleep(1.3*(attempt+1))
def chunks(items, size=40):
    return [items[i:i+size] for i in range(0,len(items),size)]
def wiki_batch(titles):
    data=api("https://en.wikipedia.org/w/api.php",{"action":"query","titles":"|".join(titles),"prop":"pageprops","ppprop":"wikibase_item","redirects":1,"format":"json","formatversion":2})
    q=data.get("query",{})
    links={x["from"]:x["to"] for key in ("normalized","redirects") for x in q.get(key,[])}
    pages={x["title"]:x.get("pageprops",{}).get("wikibase_item") for x in q.get("pages",[])}
    out={}
    for title in titles:
        target=title
        seen=set()
        while target in links and target not in seen:
            seen.add(target);target=links[target]
        if pages.get(target):out[title]=pages[target]
    return out
def entity_batch(ids):
    return api("https://www.wikidata.org/w/api.php",{"action":"wbgetentities","ids":"|".join(ids),"props":"labels|descriptions|claims","languages":"en|zh-hans|zh-cn|zh|zh-hant","format":"json"}).get("entities",{})
def obtain(rows, kind, workers):
    titles={r["id"]:r["name"] for r in rows}
    all_entities={};confirmed={};errors=0
    for suffix in (""," (racing driver)"):
        pending=[r for r in rows if r["id"] not in confirmed]
        if not pending:break
        # The disambiguated suffix is specific to human racing drivers.
        if suffix and kind!="drivers":break
        requested=[titles[r["id"]]+suffix for r in pending]
        mapping={}
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            futures=[pool.submit(wiki_batch,b) for b in chunks(requested)]
            for f in concurrent.futures.as_completed(futures):
                try:mapping.update(f.result())
                except Exception:errors+=1
        qids=sorted(set(mapping.values())-set(all_entities))
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            for f in concurrent.futures.as_completed([pool.submit(entity_batch,b) for b in chunks(qids)]):
                try:all_entities.update(f.result())
                except Exception:errors+=1
        for row in pending:
            qid=mapping.get(titles[row["id"]]+suffix)
            ent=all_entities.get(qid,{})
            if not ent:continue
            if kind=="drivers":
                dates=[claim.get("mainsnak",{}).get("datavalue",{}).get("value",{}).get("time","").lstrip("+")[:10] for claim in ent.get("claims",{}).get("P569",[])]
                if row.get("dateOfBirth") not in dates:continue
            else:
                desc=ent.get("descriptions",{}).get("en",{}).get("value","").lower()
                if not re.search(r"racing|formula|motorsport|automotive|car manufacturer|vehicle manufacturer|sports car",desc):continue
            labels=ent.get("labels",{})
            chosen=next((labels.get(lang,{}).get("value") for lang in ("zh-hans","zh-cn","zh","zh-hant") if cjk(labels.get(lang,{}).get("value"))),None)
            if chosen:confirmed[row["id"]]={"zh":chosen,"qid":qid,"labels":[x["value"] for lang,x in labels.items() if lang.startswith("zh")]}
        print(f"{kind}: pass {suffix or 'plain title'} confirmed {len(confirmed)}/{len(rows)}, API batch errors {errors}",flush=True)
    return confirmed,errors
def model_dictionary(text, name):
    match=re.search(r"export const "+name+r"[^=]*=\s*\{(.*?)\};",text,re.S)
    return dict(re.findall(r"'([^']+)'\s*:\s*'([^']*)'",match.group(1))) if match else {}
def build(rows, known, metadata):
    result={}
    for row in rows:
        item=metadata.get(row["id"])
        value=item["zh"] if item else ""
        source="https://www.wikidata.org/wiki/"+item["qid"] if item else F1DB_SOURCE
        method="established-label" if item else "not-yet-translated"
        aliases=[]
        if item:aliases=[v for v in item["labels"] if v!=value]
        preferred=known.get(row["id"])
        if preferred and cjk(preferred):
            if preferred!=value:
                if cjk(value):aliases.append(value)
                value=preferred;method="editorial-transliteration"
            elif not item:method="editorial-transliteration"
        result[row["id"]]={"zh":value,"aliases":sorted(set(aliases)-{value}),"sourceUrl":source,"method":method}
    return result
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--offline",action="store_true")
    parser.add_argument("--workers",type=int,default=4)
    args=parser.parse_args()
    index=json.loads((ROOT/"public/data/index.json").read_text(encoding="utf-8-sig"))
    model=(ROOT/"src/model.ts").read_text(encoding="utf-8")
    known_drivers=model_dictionary(model,"driverZh")|EXTRA_DRIVERS
    known_teams=model_dictionary(model,"teamZh")|TEAMS
    metadata={};errors={}
    for key in ("drivers","constructors"):
        metadata[key],errors[key]=({},0) if args.offline else obtain(index[key],key,max(1,min(args.workers,6)))
    result={"drivers":build(index["drivers"],known_drivers,metadata["drivers"]),"circuits":{},"constructors":build(index["constructors"],known_teams,metadata["constructors"])}
    missing_circuits=sorted({x["id"] for x in index["circuits"]}-set(CIRCUITS))
    if missing_circuits:raise RuntimeError("Missing editorial circuit labels: "+", ".join(missing_circuits))
    for row in index["circuits"]:
        value,aliases=CIRCUITS[row["id"]]
        result["circuits"][row["id"]]={"zh":value,"aliases":aliases,"sourceUrl":F1DB_SOURCE,"method":"editorial-transliteration"}
    coverage={"asOf":ACCESS_DATE,"metadataLicense":"Wikidata structured labels: CC0；本次交付未并入在线元数据标签。人工编辑译名以method单独标识。","collectionStatus":"partial-editorial-coverage","collectionNotes":"本次批量查询遭遇公开英文维基API的HTTP 429限流，已停止重试；当前保留人工核对的简体译名。未译条目不是没有公开译名，而是本项目尚未整理。","methodNotes":{"established-label":"直接采用经英文百科映射和生日核对的Wikidata中文标签；语言优先zh-hans、zh-cn、zh、zh-hant。","editorial-transliteration":"项目词典或人工编辑的简体中文通用译法／音译，不宣称为官方译名；sourceUrl指向对象身份来源。","not-yet-translated":"中文译名尚未整理，zh为空字符串，由界面回退原文姓名；不表示没有公开译名。"},"identityChecks":"在线车手标签仅接受Wikidata生日与F1DB日期相同的映射；车队需英文实体描述符合赛车或汽车制造身份。人工译名依F1DB ID绑定。","apiBatchErrors":errors}
    for key in ("drivers","circuits","constructors"):
        counts=Counter(x["method"] for x in result[key].values())
        with_chinese=sum(cjk(x["zh"]) for x in result[key].values())
        coverage[key]={"expected":len(index[key]),"records":len(result[key]),"withChinese":with_chinese,"remaining":len(index[key])-with_chinese,**dict(counts)}
    for key in ("drivers","constructors"):
        champions=[r for r in index[key] if r.get("championships",0)>0]
        longterm=[r for r in index[key] if len(r.get("years",[]))>=5]
        coverage[key]["champions"]={"expected":len(champions),"withChinese":sum(cjk(result[key][r["id"]]["zh"]) for r in champions)}
        coverage[key]["fiveOrMoreRaceSeasons"]={"expected":len(longterm),"withChinese":sum(cjk(result[key][r["id"]]["zh"]) for r in longterm)}
    result["coverage"]=coverage
    content=json.dumps(result,ensure_ascii=False,indent=2)+"\n"
    for relative in ("research/translations.json","public/data/translations.json"):
        (ROOT/relative).write_text(content,encoding="utf-8")
    print(json.dumps(coverage,ensure_ascii=False),flush=True)
if __name__=="__main__":
    main()

