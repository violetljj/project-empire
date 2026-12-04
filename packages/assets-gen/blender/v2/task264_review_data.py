"""Ship names, authored module names, and Chinese VAT review captions."""

SHIPS = {
    "v2_fishing_boat_west_europe": ("圣盾王国", "渔船", "task264_fishing"),
    "v2_war_galley_steppe_nomad": ("苍穹汗国", "战舰", "task264_steppe_galley"),
    "v2_cannon_galleon_west_europe": ("圣盾王国", "重炮盖伦", "task264_galleon"),
}
CLIPS = {"idle": "待机", "walk": "航行", "gather": "采集", "build": "建造", "attack": "攻击", "death": "沉没"}
MAPPING_ZH = {
    "task264_fishing": {
        "idle": "船身轻摇，帆和桅旗随之摆动。", "walk": "船身起伏，艉桨摆动。",
        "gather": "舷侧抄网上下摆动。", "build": "网架转动，抄网向上提起。",
        "attack": "船身侧倾转向，舷侧网具随动。", "death": "船身大幅侧倾，向水线下沉。",
    },
    "task264_steppe_galley": {
        "idle": "皮筏轻摇，马鬃旗下的垂带摆动。", "walk": "双浮筒随船起伏，两舷长桨划动。",
        "gather": "长桨收住，信号鼓轻晃。", "build": "船身缓摆，长桨收住。",
        "attack": "船首木弩回弹，双浮筒随船体向后退。", "death": "长桨收住，双浮筒侧倾下沉。",
    },
    "task264_galleon": {
        "idle": "船身轻摇，帆面和主桅旗摆动。", "walk": "船身倾侧，帆桁与舵摆动。",
        "gather": "船位保持，甲板绞盘转动。", "build": "船身缓摆，甲板绞盘转动。",
        "attack": "右舷四炮齐射，炮口内收，船体向左舷后坐。", "death": "船身逐渐倾侧，向水线下沉。",
    },
}
CIVS = {"west_europe": "圣盾王国", "steppe_nomad": "苍穹汗国"}
ATTACK = {
    "task264_steppe_galley": ("BowRig", "木弩回弹", "船首木弩", (1,-.55,.69)),
    "task264_galleon": ("BroadsideR", "右舷齐射", "右舷前炮门", (.64,-1.02,.40)),
}

FLEET_CAPTIONS = {
    "west_fleet": {
        "transport_ship": {
            "idle":"空甲板随船轻摇，船艏跳板竖起。", "walk":"尾舵摆动，船尾小旗随之摇摆。",
            "gather":"艏部跳板放低再收起。", "build":"跳板向外翻下再回收。",
            "attack":"跳板保持收起，船体向船尾退开。", "death":"阔甲板侧倾，船身下沉。",
        },
        "war_galley": {
            "idle":"艏台高出水面，两舷长桨停住。", "walk":"四对长桨划动，短帆随船倾转。",
            "gather":"长桨收住，船身起伏。", "build":"船身轻摇，三角旗摆动。",
            "attack":"船首弩架向后回弹，船身随后向船尾退。", "death":"盾列与桅杆随船侧倾下沉。",
        },
        "fire_ship": {
            "idle":"船头铜兽首随船轻晃。", "walk":"长桨划动，尾部遮棚随船起伏。",
            "gather":"船身缓摆，船头喷口轻晃。", "build":"船尾旗摆动，船身起伏。",
            "attack":"船头兽首喷口回弹，船体向船尾后坐。", "death":"船身侧倾，船首随之沉没。",
        },
        "demolition_raft": {
            "idle":"陶罐随船身在支架里轻摇。", "walk":"低平板船起伏，船尾小旗摆动。",
            "gather":"船身轻晃，罐货跟着摇。", "build":"板筏与罐货一同起伏。",
            "attack":"罐架短时晃动，板筏向船尾后坐。", "death":"板筏与罐货一起侧倾沉没。",
        },
    },
    "steppe_workboats": {
        "fishing_boat": {
            "idle":"圆底皮船轻摇，方形渔网悬在舷外。", "walk":"成对短桨划动，皮船俯仰。",
            "gather":"网架下摆再抬起，四角网随动。", "build":"挑杆摆到舷外再回到支架。",
            "attack":"网架随船偏转，皮船朝船尾退开。", "death":"网架随圆底皮船翻侧下沉。",
        },
        "transport_ship": {
            "idle":"船首跳板抬起，后方小旗晃动。", "walk":"双桨划动，低平货台随船起伏。",
            "gather":"木条跳板向下翻，再回升。", "build":"跳板放下后收回货台。",
            "attack":"前跳板保持抬起，绑扎货台向船尾后坐。", "death":"货台、捆索与跳板一起倾沉。",
        },
    },
    "steppe_warfleet": {
        "fire_ship": {
            "idle":"高举的船首喷口随筏轻摇。", "walk":"两舷长桨在船首下方划动。",
            "gather":"长桨停住，筏身缓摆。", "build":"尾舵轻摆，毡篷起伏。",
            "attack":"前伸喷口回弹，皮筏向船尾后坐。", "death":"筏身侧倾下沉，高喷口随之没入。",
        },
        "demolition_raft": {
            "idle":"陶罐立在两只皮浮筒之间。", "walk":"短桨划动，载罐皮筏起伏。",
            "gather":"短桨收住，陶罐随筏摇摆。", "build":"艉桨摆动，罐架缓晃。",
            "attack":"大陶罐随架俯仰，浮筏同时向船尾退。", "death":"大陶罐随皮筏翻侧下沉。",
        },
        "cannon_galleon": {
            "idle":"毡篷随船身轻摇，马鬃旗摆动。", "walk":"桨列在高艏台下划动。",
            "gather":"长桨收住，艏炮朝前。", "build":"尾舵调整，旗面摆动。",
            "attack":"舰首重炮向后滑，整条筏舰向船尾后坐。", "death":"前甲板侧倾，重筏沉入水下。",
        },
    },
}
