"""The six land cards, their culture-specific comparison units and motion captions."""

WEST, STEPPE = "west_europe", "steppe_nomad"
CART, PIONEER, MEDIC = "trade_cart", "field_pioneer", "hospitaller_standard"
ROLES = (CART,PIONEER,MEDIC)
STYLES = (WEST,STEPPE)


def asset(role,style):
    return f"v2_{role}_{style}"


UNITS = {asset(role,style):(role,style) for style in STYLES for role in ROLES}
CALIBRATION_CART = asset(CART,STEPPE)
CAMERAS = {CART:(1.25,-.63,.52), PIONEER:(-.93,-1.20,.38), MEDIC:(.85,-1.40,.41)}
CLIPS = {"idle":"待机","walk":"行进","gather":"采集","build":"建造","attack":"攻击","death":"倒地"}

NAMES = {asset(CART,WEST):"敞厢商队牛车", asset(CART,STEPPE):"毡篷商队牛车",
         asset(PIONEER,WEST):"战垒工兵", asset(PIONEER,STEPPE):"战垒工兵",
         asset(MEDIC,WEST):"圣盾掌旗医官", asset(MEDIC,STEPPE):"赭衣掌旗医官"}
for style in STYLES:
    for role,caption in (("shield_swordsman","重盾剑士"),("standard_bearer_spearman","掌旗长矛兵"),
                         ("spearman","长矛兵"),("villager","村民")):
        NAMES[asset(role,style)] = caption

REFERENCE = {CART:"villager",PIONEER:"shield_swordsman",MEDIC:"standard_bearer_spearman"}
SHEET_UNITS = {
    style:[asset(item,style) for role in ROLES for item in (role,REFERENCE[role])]
    for style in STYLES
}
SHEET_UNITS[WEST].append(asset("spearman",WEST))  # Retain the approved western pilot's second infantry control.

NOTES = {
    CART:("负重休息，牛耳和尾巴轻动。","挽牛交替落蹄，车轮随步伐向前滚。",
          "停驻等候，牛低头嚼草。","牛抬头，挽具随身姿牵动。","受惊缩颈低头。","牛屈膝卧倒，货车停住。"),
    PIONEER:("肩扛工具，站立呼吸。","扛镐迈步，木桩随背架起伏。",
             "用镐翻土。","以镐背向下夯地。","举镐并向下挥落。","携背架与工具一同跌倒。"),
    MEDIC:("持旗站立，扫视四周。","旗随步幅轻摆，药囊贴身。",
           "左手探向药囊取绷带。","俯身向前下方敷药。","左手摊掌，示意伤者靠拢。","侧身倒下，旗杆落地。"),
}
