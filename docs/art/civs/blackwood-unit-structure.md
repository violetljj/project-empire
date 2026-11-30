# 黑林隘道单位制作参照

沿用两张已审片的文明设定。逐兵种正侧面用内置 ImageGen 补绘，人物体块和装备连接按下述结构复核。图中用蓝与青区分版面，实际玩家颜色来自席位，宽十字和双人字作为独立贴花。 [圣盾王国制作稿](west_europe/unit-model-sheet.jpg) · [苍穹汗国制作稿](steppe_nomad/unit-model-sheet.jpg)

## 人体与装备

- 先标肩峰、胸廓下缘、髂嵴、肘、髌骨和踝。肩关节接在胸腔上方的肩带，腿从骨盆两侧落下。站姿校验头身比、肩宽、髋膝踝轴和前后脚掌支撑，跑步时复核肘膝折叠处体积。 [OpenStax 人体附肢骨骼](https://openstax.org/books/anatomy-and-physiology-2e/pages/8-introduction) · [Uldis Zarins 的胸腔与骨盆形体参照](https://anatomy4sculptors.com/blog/understanding-the-human-figure-book/)
- 关节处布连续的环线，受力侧和折叠侧留出不同空间。套在可动部位上的袖口、护膝和甲片跟着同一骨段转动。粗糙度、织纹、锁甲和磨损烘进贴图，面数留给体块、衣甲的真实边缘与形变。 [Blender Studio 布线与关节形变](https://studio.blender.org/blog/live-retopology-at-bcon22/)
- 圣盾村民用敞口兜帽和有垂坠的束带长衣。枪兵靠长直枪与壶盔辨认，剑盾兵看封闭面甲、弧面叠肩甲和长鸢盾，弓兵看软兜帽、弓身和弓弦。护肩的上缘接颈甲，下缘用带束在上臂，盾背要有握把或前臂带。 [Royal Armouries 护肩结构实物](https://royalarmouries.org/collection/object/object-36658)
- 苍穹村民用交领毛毡、圆锥软帽和分叉衣摆。枪兵保留直杆轮廓，剑盾兵用窄片叠甲、圆盾和弯刃。两种弓兵的弓弦分别固定在弓梢，骑兵另有鞍袋和贴身的短衣摆。

## 马体与动作

- 西欧战马取高鬐甲、宽肩胸、上拱颈和收起的腹线。草原马降低肩高，用较短的背、深胸、较低的颈线和清楚的鞍袋区别。两种马都沿肩胛、肘、前腕、系部与蹄，以及髋、后膝、飞节和系部定位。 [LSU／UGA 马科 CT 骨架与关节研究](https://www.jove.com/t/62276/construction-realistic-whole-body-three-dimensional-equine-skeletal)
- 鞍落在鬐甲之后，腹带从鞍两侧收进胸腹，脚跟着马镫位置，缰绳沿马颊去嘴衔。西欧马具在头胸和鞍边形成较重轮廓，草原马保留肩胸和腿的形体。 [大都会艺术博物馆马铠和鞍具](https://www.metmuseum.org/exhibitions/listings/2005/armored-horse)
- 动作审片统一相机、尺度和取帧相位。看步行四拍、跑动支撑和悬空、重心上下起伏、骑手跟随、攻击伸展与收力、倒地接触。缩回默认镜头后用黑色轮廓观察兵种与正面方向。 [IFCE 马的步态与落蹄顺序](https://equipedia.ifce.fr/en/equipedia-the-universe-of-the-horse-ifce/equestrian-instruction-and-teaching/didactics-and-equestrian-techniques/interdisciplinary-principles/the-horses-gaits-definitions-and-figures) · [Valve 的游戏视角剪影原则](https://help.steampowered.com/en/faqs/view/0688-7692-4D5A-1935)

## 单图生成通用人体底模

内置 ImageGen 生成 1024 × 1536 的单人全身参考。保留 A 姿势、脚掌接地和中性打底，方便导出 GLB 后检查关节布线、绑骨和换装。 [通用人体模板 PNG](human-base-a-pose.png)

<details>
<summary>图像生成提示词</summary>

```text
Use case: stylized-concept. Generate one immaculate single-view, full-body human model reference image for IMAGE-TO-3D reconstruction, for an original medieval RTS with grounded miniature stylized realism. Portrait 2:3, front camera with a very subtle 12–15 degree turn around the upright figure so the nose, ribcage depth, and toes are visible, near-orthographic long focal length, physically plausible proportions. EXACTLY ONE adult human body and one head, no inset, no charts, no writing or alternate view. A broadly usable adult medium-build masculine-neutral base figure, approximately 7–7.25 measured head heights tall, realistic small-to-mid-size skull and jaw, neutral expression, close-shaven scalp with visible ear outlines. Nude is not desired; dress them in a warm gray matte fitted short-sleeved crew-neck base shirt and close-fitting matte warm-gray athletic leggings with no pockets or hardware, no belt, subdued seam detail. Hands and feet exposed, real thumb placement and five natural fingers on each hand, subtle not exaggerated. Feet flat and about hip-width, straight to slightly outward toe line. Relaxed symmetrical modeling A-pose, upper arms angled 38 degrees off the torso, elbows extended nearly straight, wrists natural, inner arm silhouette fully separate from torso and thighs. Anatomically credible shape: shoulder girdle softly joins neck to deltoids, rib cage and pelvis are two clearly distinguished volumes joined by a gently tapering abdomen, realistic proportional upper arm/forearm and thigh/shin length, neither huge helmet head nor comic-game block limbs, defined knees, tapering ankles, plausible arches and toes. Ordinary capable human physique, believable weight and smooth continuous surfaces, softly simplified like a beautiful matte resin atelier model. Full figure head to toes centered with 11 percent safe top/bottom margins. Seamless pale warm-gray backdrop with mild contrast behind silhouette, wide soft even neutral studio illumination, subtle thin contact shadow only beneath feet. No stands, no scenery, no props, no weapons, no jewelry, no long hair, no armor, no cloaks, no labels, no grid, no graphic arrows, no decorative frame. Material treatment quiet enough for modeling, no glossy plastic, no heavily baked one-directional shadows. Favor perfectly clear pose and anatomy over fantasy styling.
```

</details>
