"""Buildable modules. Fit the actual closed footprint, not the exhibition's
sixteen-tile gate. The blind vault is a storeroom, never a false passage."""
from ford_gallery import store, span
from ford_square import exchange
from ford_exchange import build as weigh
from ford_spur_wood import banner
from ford_homes_parts import jetty, chimney, pots

def fit(k,start,w,d,height=1.,base=0.,x=0.,y=0.):
    points=k.verts[start:]
    lo=[min(p[i] for p in points) for i in range(3)]
    hi=[max(p[i] for p in points) for i in range(3)]
    scale=min(w/(hi[0]-lo[0]),d/(hi[1]-lo[1]))
    k.verts[start:]=[((a-.5*(lo[0]+hi[0]))*scale+x,(b-.5*(lo[1]+hi[1]))*scale+y,
                      (z-lo[2])*scale*height+base) for a,b,z in points]


def shop_plinth(k):
    # The outer strip belongs to the same closed 2x2 lot as the dwelling.
    # Keep the plinth centred so all tiers share the same shop attachment.
    lo=min(p[0] for p in k.verts)
    w=max(p[0] for p in k.verts)-lo
    k.verts[:]=[(-.981+(x-lo)*1.564/w,y,z) for x,y,z in k.verts]
    k.box((0,0,.023),(1.984,1.941,.046),'stone')


def home(k,kind):
    from ford_lane import crofter
    from ford_homes import build
    if kind in ('potter','thatcher'):
        from ford_crofts import rear
        crofter(k,kind=='thatcher')
        rear(k,kind)
    else:
        build(k,kind)
    h={'inn':1.095,'weaver':1.01,'grower':.951,'potter':1.191,'thatcher':1.021,'baker':.927}.get(kind,1.)
    fit(k,0,1.974,1.969,h)
    if 'team' not in k.mats:
        banner(k,.56,-.929,1.03,.24,.49)
    shop_plinth(k)


def starter(k,style):
    """Single-storey workshop with sleeping loft. Keep its own chimney
    lower than the merchant households opened at the second tier."""
    from ford_homes_parts import canopy
    from aegis_dyers_craft import window,arc_door
    clay=style=='malt'
    k.box((0,.101,.371),(1.683,1.388,.73),'honey' if clay else 'plaster')
    k.box((0,.101,.112),(1.774,1.453,.224),'stone')
    jetty(k,0,.101,1.69,1.408,.753,1.214,1.964,
          'lime' if clay else 'plaster','umber_tile' if clay else 'slate',
          turn=clay,wing=.131)
    for s in [-1,1]:
        k.box((s*.814,-.581,.357),(.094,.111,.71),'oak')
        window(k,s*.851,.208,.48,.314,.337,True if s>0 else 'left')
    arc_door(k,.422,-.612,.042,.354,.658)
    window(k,-.298,-.616,.49,.481,.324,shutters=True)
    window(k,.072,-.772 if clay else -.631,.978,.265,.259)
    if not clay:
        window(k,0,-.633,1.438,.26,.245)
    pots(k,-.302,-.71,.297,.529,5 if clay else 7)
    chimney(k,-.589 if clay else .566,.35,2.089 if clay else 1.842,.185,clay)
    canopy(k,-.322,1.008,-.621,-.942,.857,.158,
           ['team','linen','team','linen','team'] if not clay else ['madder','linen','madder'])
    for x in [-.788,.156]:
        k.box((x,-.89,.343),(.056,.051,.686),'oak')
    if clay:
        banner(k,.693,-.703,1.202,.211,.421)
    from ford_crofts import rear
    rear(k,style)
    fit(k,0,1.967,1.95,1.221 if clay else 1.146)
    shop_plinth(k)


def furnish(emit):
    from ford_quays import arbor
    from ford_gatehouse import portal
    from ford_dwellings import build as dwelling
    from ford_watch import build as watch
    from ford_smithy import build as smithy
    from ford_post import build as post
    from ford_fletchers import build as fletchers
    from ford_engine import build as engine
    from ford_wind import build as windmill
    from ford_dovecote import build as manor
    from ford_chapter import build as chapter
    from ford_infirmary import build as hospital
    from ford_lists import build as lists
    from ford_caravan import build as posthouse
    from ford_timber import build as timber
    from ford_assay import build as assay
    emit('windmill','lot-mill',windmill)
    emit('residence','lot-estate_manor',manor)
    emit('residence','lot-lumber_camp',timber)
    emit('residence','lot-mining_camp',assay)
    emit('workyard','lot-chapter_house',chapter)
    emit('workyard','lot-aegis_hospital',hospital)
    emit('workyard','lot-jousting_arena',lists)
    emit('residence','lot-neutral_market',posthouse)
    for name, builder in [('barracks',watch), ('blacksmith',smithy), ('stable',post),
                          ('archery_range',fletchers), ('siege_workshop',engine)]:
        emit('workyard','lot-'+name,builder)
    for name in ('oriel','vintner'):
        emit('residence','lot-'+name,dwelling,name)
    for name in ('malt','flax'):
        emit('residence','lot-'+name,starter,name)
    for gap in [1,2,3]:
        emit('exchange','cross-'+str(gap),span,gap)
        emit('exchange','cross-arbor-'+str(gap),span,gap,arbor)
        emit('exchange','cross-bell-'+str(gap),portal,gap)
    from ford_strip import build as strip
    for i,name in enumerate(('farm','barley','glean')):
        emit('arable','lot-'+name,strip,i)
    for kind in ['potter','thatcher','grower','weaver','inn','baker']:
        emit('residence','lot-'+kind,home,kind)
    for i,name in enumerate(('granary','sheaf','linen','herbal','tally')):
        emit('residence','lot-'+name,store,i)
    emit('exchange','lot-market',exchange)
    emit('exchange','lot-weigh',weigh)
