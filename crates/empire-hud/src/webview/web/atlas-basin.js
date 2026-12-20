import { bank, birds, cirrus, ridge } from './horizon.js';
import { mason } from './citadels.js';

const rock = '#3b3538', ore = '#f7c269', beam = '#2b2a35';

// The rope is always vertical. Bracing and the upper block rotate with
// the arm, while the load and the haul line take the other two directions.
function hoist(b, x, y, scale) {
  const { at, line, box, oval, poly, path, c } = b;
  at(x, y, scale, () => {
    const timber = (x, y, u, v, w) => {
      line(x,y,u,v,beam,w);
      line(x,y-w*.32,u,v-w*.32,'#a46d42',w*.14);
    };
    for (const s of [-1, 1]) {
      timber(s*47, 0, s*4, -68, 9);
      timber(s*45, -6, -s*5, -45, 5);
    }
    timber(0, 1, 0, -145, 17); box(-11,-133,22,7,rock);
    line(-141,-178,-2,-139,beam,2);
    line(-2,-139,54,-60,beam,2);
    timber(-144,-169,65,-48,12); timber(-79,-131,0,-35,9);
    timber(-73,-128,15,-9,4);
    timber(-103,-147,-12,-53,4);
    line(-141,-179,-18,-43,beam,2);
    line(-148,-172,-148,-44,beam,2); line(-143,-172,-143,-44,beam,1.3);
    for (const [u,v] of [[-140,-171],[-145,-44]]) {
      oval(u,v,8,8,beam); oval(u,v,4,4,'#9a6132'); oval(u,v,1.6,1.6,ore);
    }
    line(-145,-42,-167,-14,rock,2); line(-145,-42,-124,-14,rock,2);
    path('M-172 -14H-120L-128 7H-163ZM43 -58H69L79 -24H36Z',beam);
    for (let u = 0; u < 3; u++) {
      box(-165+u*14,-12,12,16,'#604032');
      box(46+u*7,-51,4,21,rock);
    }
    box(-170,-14,47,2.5,ore);
    poly([-167,-14,-158,-20,-152,-18,-144,-24,-139,-19,-135,-19,-124,-14],ore);
    box(-18,-84,37,9,beam); box(-14,-140,28,4,beam);
    at(-8, -34, 1, () => {
      oval(0,0,28,28,beam); oval(0,0,23,23,'#895f45'); oval(0,0,19,19,'#3d3130');
      for (let i=0; i<12; i++) {
        c.rotate(Math.PI/6);
        line(0,0,0,-24,beam,3.5); line(0,-25,0,-29,ore,1.1);
      }
      oval(0,0,7,7,'#ae6c3f'); oval(0,0,4,4,beam);
    });
  });
}

// Walk the exposed wall in fractured shelves. The direction of every
// lit edge is tied to the same sun above the copper-coloured basin.
function shelf(b, keys, shade, tint, depth, gold = false) {
  const { rand, poly, wash, c, line } = b;
  const rim = b.contour(keys, .22, 3);
  const y = Math.min(...keys.filter((_,i) => i%2));
  poly([...rim, keys.at(-2),950,keys[0],950], wash(y,y+depth,tint,shade,'#242c37'));
  c.save(); c.clip();
  for (let i=2; i<rim.length-2; i+=2) {
    const u = rim[i], v = rim[i+1], w = rand(5, 38), h = rand(.1,1.14)*depth;
    if (rand() < .47) continue;
    poly([u,v-8, u+w,v-8, u+w*.73,v+h*.5, u+w*.38,v+h, u+w*.17,v+h*.42],
      rand()<.5 ? '#181e3052' : '#ffe2a520');
    if (w > 24) poly([u,v-2, u+w*.26,v, u+w*.17,v+h*.53, u-3,v+h*.76], '#221c2c5c');
  }
  for (let i=2; i<rim.length; i+=2) {
    const x=rim[i], h=rim[i+1], x0=rim[i-2], h0=rim[i-1];
    const s = rand();
    line(x0,h0,x,h, s>.25 ? '#ffd184' : tint,rand(3,9));
    if (s < .38) continue;
    line(x0,h0+9,x+rand(-2,8),h+9,'#301b2f59',rand(1,3));
    const k = rand(14,depth);
    line(x,h+k,x+rand(3,45),h+k-rand(0,8),'#efc99543',rand(.8,2.5));
  }
  if (gold) {
    for (let i=0; i<11; i++) {
      const x = rand(706,946), v = rand(396,566), s=rand(6,19);
      poly([x,v, x+s*.46,v-s*.7,x+s,v-s,x+s*.81,v,x+s*.09,v+s], '#d79244');
      poly([x,v, x+s*.46,v-s*.7,x+s,v-s,x+s*.38,v], ore);
      if (i%3===0) b.glow(x,v,s*2,s*2,'#ffae3a73','#ffb94b00');
    }
  }
  c.restore();
}

function rails(b, x, y, s, spans, distance, incline) {
  const { at, line, box } = b;
  at(x,y,s,()=>{
    for (let i=0; i<spans; i++) {
      const u=i*distance, v=incline*i, e=u+distance, f=v+incline;
      box(u-3,v-15,6,136,beam); box(u-3,v-16,2,101,'#936138');
      line(u,v+6,e,f+89,beam,5); line(u,v+89,e,f+6,beam,4);
      line(u,v+89,e,f+89,beam,7);
      line(u,v,e,f,beam,10); line(u,v-5,e,f-5,'#f3b463',2);
      line(u,v-14,e,f-14,beam,2);
      if (i%3===1) {
        box(u-2,v-21,4,7,ore);
        b.glow(u,v-17,16,22,'#ffbe5a9f','#fc8c3100');
      }
    }
  });
}

export function basin(b) {
  const { box, wash, glow, poly, path, rand, line, at, tree } = b;
  const { village, pennant, keep } = mason(b,beam,'#845741','#d69350','#423342','#8c3426');
  box(0,0,1600,900, wash(0,414,'#294461','#708aa3','#f1c594','#ffcc80'));
  cirrus(b,175,144,'#fff6cb',-.03);
  glow(437,248,509,338,'#fff0c2','#ffe3a863','#fff2da00');
  bank(b,-90,168,544,90,'#77596e84','#f8cfa2',.05);
  bank(b,702,169,729,135,'#60557181','#ffebab',-.13);
  ridge(b,[0,180, 137,206, 190,151, 267,181, 384,68, 424,129, 447,120, 599,245, 670,212, 710,227, 900,114, 954,134, 1160,70, 1273,177, 1600,87],
    '#6a6376',.75,'#f8c089',0,'#fff2d6');
  poly(b.contour([239,218, 332,132, 354,120, 384,68, 422,129, 447,120, 509,178],.49).concat(
    [463,158,446,137,447,159,405,131,385,106,363,145,377,104,337,158,352,127,324,161,301,171]), '#ffecdac2');
  glow(452,237,351,223,'#ffd892cf','#ffedce00');
  ridge(b,[0,210, 137,173, 189,194, 339,294, 484,250, 546,324, 747,263, 971,161, 1080,223, 1260,109, 1600,171],
    '#574f62', .69,'#d69262',11,'#ffc684');
  b.sun(535,212,36,'#fff3cf');
  birds(b,317,205,5,.6,rock);
  shelf(b,[0,288, 160,249, 259,263, 282,299, 351,321, 375,359, 493,365, 667,341, 715,306, 1032,240, 1600,198], '#925443','#b8764c',188);
  at(0,0,1,()=>{
    keep(319,304,.41,97,false);
    village(330,316,109,28,11,.53);
    rails(b,389,346,.36,12,61,-2.3);
  },.7);
  glow(468,320,428,202,'#ffcc82a8','#ffc48900');
  shelf(b,[0,454, 269,439, 511,467, 687,410, 795,341, 841,350, 883,286, 1000,273, 1226,198, 1379,227, 1600,133], '#483643','#ab6642',178);
  village(896,285,166,-36,11,.75);
  keep(962,273,.61,113,false); pennant(962,193,.56);
  glow(509,426,345,231,'#ffc36893','#f3c68700');
  // Slanted haul bridge meets the floor of the quarry, not the skyline.
  rails(b,266,443,.78,11,56,3.5);
  shelf(b,[0,413, 176,362, 337,411, 402,487, 450,502, 523,511, 595,469, 677,463, 753,447, 841,493, 1050,510, 1600,436],
    '#543d36','#9e684d',137);
  for (let i=0;i<65;i++){
    const x=rand(18,412);
    tree(x,418+Math.max(0,x-312)*.69, rand(28,81),'#41383b');
  }
  // A timber cap protects the opening in the cliff.
  shelf(b,[706,505, 738,449, 744,414, 754,343, 941,343, 967,388, 1121,394, 1211,341, 1600,278],
    '#43303a','#9d5837',213,true);
  for (let j=0; j<46; j++) {
    const x=rand(744,978),y=rand(353,511);
    poly([x,y,x+rand(1,8),y-6,x+rand(6,18),y-6,x+11,y+3],j%4?'#35233845':'#ffc36b47');
  }
  for (const x of [830,873,917]) {
    path('M'+x+' 463v-48l16 -11l16 11v48Z','#171c28');
    box(x-3,412,4,52,'#805437'); box(x+31,412,4,52,'#75412a');
    box(x-6,410,44,6,beam); box(x-6,410,41,1.5,ore);
    box(x+10,447,6,9,ore);
    glow(x+10,448,24,22,'#dc742a99','#ef811b00');
  }
  rails(b,697,477,.66,11,53,-4);
  hoist(b,768,341,1.17);
  village(856,332,82,-4,3,.93);
  pennant(884,286,1.1,'#a03525');
  box(829,324,99,25,'#554240');
  box(829,327,112,9,rock);
  for (let x=841; x<932; x+=14) { box(x,329,6,5,ore); box(x+7,333,5,14,beam); }
  box(685,337,255,10,beam); box(687,336,230,2,ore);
  for (let i=0; i<3; i++) {
    const x=698+i*15;
    line(x,346,765,368+12*(2-i),beam,7);
    box(x,321,3,17,beam);
  }
  line(689,325,756,325,beam,2.4);
  // A loaded wagon gives the distant bridge a measure of scale.
  at(484, 447, .69, () => {
    path('M-19 -6H19L22 -21H-22Z',beam);
    path('M-21 -21L-10 -28L-4 -26L4 -30L12 -25L22 -21Z',ore);
    for (const u of [-13,13]) { b.oval(u,-4,5,5,rock); b.oval(u,-4,2,2,ore); }
    box(-20,-20,41,2,'#ce8751');
  });
  // A path of sunlight runs from the wheel to the ore below.
  glow(551,490,239,168,'#ffa95454','#fb873000');
  ridge(b,[0,251,70,331,191,397,307,460,439,492,611,615,732,578,859,559,1003,449,1410,318,1600,288],
    '#242837',.68,'#242937',47,'#c67f47');
  for (let i=0; i<60; i++) {
    const x=rand(33,297);
    tree(x,366+x*.44,rand(54,182),'#1a2732');
  }
}
