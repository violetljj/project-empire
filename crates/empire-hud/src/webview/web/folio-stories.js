// Editorial paths, not build prerequisites. The panels use the same entity
// names and silhouettes as the command dock. Mechanics examples: folio-games.
export const stories = {
  aegis_kingdom: {
    motif:'庄园兴农', rise:'靠繁荣晋升',
    unit:['royal_longbowman','皇家重长弓','修道会 · 远射','盾后压阵，别让骑兵贴身'],
    path:[['farm','开田','在城边种粮，居民自动上工'],['house','安家','用口粮养活住户，积累繁荣'],['estate_manor','立庄','让庄园覆盖更多农田'],['royal_longbowman','守隘','第三时代走修道会，长弓守路口']],
  },
  steppe_khanate: {
    motif:'游牧迁营', rise:'劫掠与粮食晋升',
    unit:['steppe_mangudai','苍狼弓骑','骑射 · 破械','绕到侧翼射击攻城器，避开枪阵'],
    path:[['steppe_pasture','放牧','以牧场代替农田，养羊也养马'],['steppe_slaughter_site','取粮','牧场旁设宰杀点，留下种群'],['scout_cavalry','袭营','换目标袭击敌方工场，攒劫掠'],['steppe_camp_wagon','迁营','打包装车，到新驻地再展开']],
  },
  xuanyao_dynasty: {
    motif:'连坊增产', rise:'靠繁荣晋升',
    unit:['repeater_crossbowman','玄甲连弩兵','远射 · 三连发','让前排拦住冲锋，连弩在后齐射'],
    path:[['house','落户','先选一坊，给作坊和市场留位'],['ward_workshop','设坊','把作坊和住宅放在同一坊内'],['market','成市','晋升后在坊内补齐市场'],['ward_official','巡税','留出通路，官吏待命时自动巡税']],
  },
  frostwolf_jarldom: {
    motif:'袭掠扬名', rise:'凭累计名望晋升',
    unit:['frost_berserker','霜狼狂战士','近战 · 破屋','突袭工场，别在箭雨下久留'],
    path:[['farm','备粮','不靠常规商车，先保住后方生产'],['militia','分兵','一队看守家园，一队出城探路'],['fjord_axe','袭扰','打击敌方工场或兵营，积累名望'],['saga_champion','召将','召将用余额，不扣累计名望']],
  },
  solaris_dominion: {
    motif:'护送献贡', rise:'为神殿加层晋升',
    unit:['eagle_scout','鹰羽斥候','步行 · 俘获','接近重伤步兵，提防敌人救回俘虏'],
    path:[['sun_pyramid','立殿','先建太阳神金字塔，预留归路'],['eagle_scout','猎俘','找重伤步兵，骑兵不能俘获'],['militia','护送','让其他部队守住押送路线'],['sun_pyramid','加层','备好贡品，正午献贡更快']],
  },
  crescent_sultanate: {
    motif:'金市募兵', rise:'用黄金晋升',
    unit:['imperial_camel','沙海重驼兵','近战 · 反骑','迎击来袭的骑兵，绕开长枪'],
    path:[['oasis_well','找水','远离水源时先用水井打开建造区'],['mining_camp','采金','黄金既要晋升，也要应急募兵'],['market','签约','缺守军时，查看市场的雇佣契约'],['trade_cart','通商','派车跑商，留兵守住商路']],
  },
  aurelian_empire: {
    motif:'军区固守', rise:'备齐资源与建筑晋升',
    unit:['cataphract','皇家甲胄骑兵','重骑 · 反步兵','侧击步兵，避开正面拦截'],
    path:[['olive_estate','种植','围绕橄榄庄园安排农田'],['theme_barracks','设防','把军区驻所放在需要固守的地方'],['militia','征召','守在驻所附近，离区作战会变弱'],['cataphract','反击','本地兵守线，重骑从侧面出击']],
  },
  ironforge_guild: {
    motif:'矿轨冶炼', rise:'研究获专利晋升',
    unit:['rail_maul','轨道锤卫','近战 · 攻坚','锤击敌方建筑，避免追逐远射兵'],
    path:[['bellows_foundry','起炉','炉坊靠近矿源，伐木备燃料'],['horse_ore_cart','送矿','让矿车往返于矿场和炉坊之间'],['guild_armory','接械','军械坊紧挨炉坊，接收成品'],['research','研发','研究科技，获得晋升所需的专利']],
  },
};
