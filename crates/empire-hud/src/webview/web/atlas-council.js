// 六川原 · 赴会。The six standards over the inner road are travellers'
// colours, not the teams or the hidden positions of a particular game.
import { bank, birds, cirrus, ridge } from './horizon.js';
import { mason } from './citadels.js';
import { horse } from './ink-plains.js';

const night = '#142735', brass = '#f6cd83', white = '#fff5c1';
const colours = ['#2b5578', '#ad402e', '#c28227', '#27716d', '#823750', '#43578a'];

function daybreak(b) {
  const { box, wash, glow, sun, line, rand } = b;
  box(0, 0, 1600, 900, wash(0, 305, '#27465e', '#778995', '#e2a079', '#ffdb8e', '#fff0b2'));
  glow(570, 238, 563, 353, '#fff4b4', '#ffc76c73', '#ee985200');
  cirrus(b, 136, 136, '#fff0c2', -.1);
  bank(b, -125, 178, 760, 117, '#514a62bf', '#ffcf90', -.06);
  bank(b, 274, 160, 383, 43, '#98566b68', '#fff0b8', -.18);
  bank(b, 554, 199, 882, 142, '#655067af', '#ffd786', -.14);
  sun(581, 237, 59, '#fff9cc');
  for (let i = 0; i < 38; i++) {
    const x = rand(358, 722), y = rand(214, 294);
    line(x, y, x + rand(42, 160), y - 2, '#fff6bf57', rand(.7, 3.4));
  }
  ridge(b, [0,203, 164,158, 341,258, 396,238, 541,270, 658,258, 717,210, 753,241, 946,135, 1240,224, 1600,134],
    '#8f6872', .58, '#ffc583', 0, '#ffd586');
  ridge(b, [0,261, 238,225, 383,279, 471,268, 593,300, 754,250, 890,281, 1061,204, 1600,187],
    '#61536a', .38, '#df9661', 0, '#de9461');
  ridge(b, [0,245, 202,295, 336,308, 547,302, 665,322, 784,294, 870,298, 1061,237, 1600,272],
    '#50516a', .26, '#a68266', -7);
  glow(588, 286, 319, 142, '#ffdf89e3', '#ffb46000');
  birds(b, 501, 156, 7, .57, '#563e48');
}

function riverlands(b) {
  const { at, box, clip, grove, line, oval, path, poly, rand, wash } = b;
  const towns = mason(b, '#3e4551', '#ae7158', '#ffd588', '#894638', '#ad4632');
  box(0, 317, 1600, 550, wash(317, 600, '#d9a666', '#769071', '#486868', '#283943'));
  for (let i = 0; i < 690; i++) {
    const x = rand(-121, 1500), y = rand(317, 580), dx = (x - 576) * .05;
    poly([x,y, x+rand(14,122),y-1, x+42+dx,y+rand(1,8), x+dx,y+5],
      ['#ffcc683b','#ffdd9652','#38484e43','#36455948'][i%4]);
  }
  // River bends open out towards us. Break the reflected sunlight into bars.
  const water = 'M390 317Q561 338 433 347T503 377L547 364Q359 354 477 345T400 317Z' +
    'M899 317Q663 335 781 343T680 371L717 376Q898 347 804 342T919 317Z' +
    'M0 357Q144 337 331 373L515 376L463 404L323 384Q159 350 0 377Z' +
    'M686 394Q800 335 1104 360T1600 359V380Q1350 404 1042 374T749 411Z' +
    'M413 397Q459 429 245 430T-45 499V642L87 509Q71 484 306 466T503 409Z' +
    'M680 394Q679 414 964 432T909 516Q704 529 713 662H386Q467 517 780 492T820 453T616 412Z';
  path(water, wash(316, 550, '#ffecb4', '#9ab9b5', '#619499', '#506f80'), '#414c4f', 2);
  clip(water, () => {
    for (let i = 0; i < 1330; i++) {
      const x = rand(-23, 1252), y = rand(318, 566);
      line(x, y, x + rand(4,48), y, i%3 ? '#41627071' : '#fff0ab98', rand(.7,2));
    }
    b.glow(588, 398, 316, 243, '#fff5afdf', '#ffd37500');
  });
  for (const [x, y, w, scale] of [[207,340,155,.3], [668,332,127,.32], [943,351,195,.38], [85,404,218,.53], [950,422,215,.58]]) {
    towns.village(x, y, w, -4, 35, scale);
    towns.keep(x + w*.61, y, scale, 77);
    for (let i = 0; i < 36; i++) grove(x+rand(0,w), y+rand(-2,9), scale*rand(4,29), '#405356');
  }
  const bridge = mason(b, '#273d48', '#89604d', '#ffd594', '#555360', '#ae4337');
  for (const [x, y, s] of [[292,381,.59], [765,369,.57], [121,467,.92], [716,458,.96]]) {
    at(x,y,s, () => {
      bridge.span(0,0,14,4,5);
      for (let j = 0; j < 4; j++) line(-7+j*34,5,9+j*34,5,'#fff2b0',2);
      for (const u of [-17,119]) bridge.keep(u, 4, .25, 99, false);
    });
  }
  // Two low embankments lead from the near standards to the dais.
  for (const side of [-1,1]) at(558,418,1, () => {
    b.c.scale(side,1);
    path('M126 -22L211 -28L264 -11L323 -8L340 14L192 15L156 20L118 11Z', '#a9784b');
    path('M126 -22L211 -28L258 -11L323 -8L327 -2L258 -3L207 -17L151 -8Z', brass);
    path('M128 6L235 -1L265 9L327 9L340 16L258 16L211 9L126 17Z', '#43463f');
    for (let i=0; i<38; i++) {
      const x = rand(142,256), y = rand(2,23);
      grove(x, y, rand(5,21), i%3 ? '#4e583e' : '#7d7836');
    }
  });
  // The tiered hill is an open meeting ground, not a seventh city.
  for (const [y, w, h] of [[418,183,27], [408,150,23], [397,124,19], [389,102,15]]) {
    oval(572,y+5,w,h+2,'#263f44');
    for (let j = -14; j < 15; j++) {
      const u = 572 + w*Math.sin(j*.1), v = y + h*Math.cos(j*.1);
      line(u,v,u,v+6,'#a1784c',1.25);
    }
    oval(572,y,w,h,'#d59d54');
    oval(572,y-2,w-4,h-3,'#877940');
  }
  path('M548 385H590L607 443H527Z', '#f2b865');
  for (let j = 0; j < 11; j++) line(549-j*2,391+j*5,591+j*1.5,391+j*5,'#695041',2.2);
  for (let j = 0; j < 87; j++) {
    const x = rand(350,819);
    if (x < 517 || x > 614) grove(x, 433+rand(0,15), rand(4,24), j%2 ? '#364949' : '#596041');
  }
  // The envoys face the same oath stone. The stair remains open for the
  // delegation in the foreground.
  oval(571,383,24,3,night);
  path('M562 382L566 350L572 343L581 351L582 382Z', '#624c46',brass);
  path('M562 382L566 350L572 343V382Z', '#c17b41');
  path('M572 349L577 357L572 366L567 357Z',white);
  for (const x of [497,513,528,607,623,639]) {
    const y = 397-(x-569)**2*.0024;
    oval(x+1,y,10,1.55,'#5e433b');
    path('M'+x+' '+y+'l-5 -1 2 -13 4 -4 5 17Z',night);
    oval(x,y-17,3,3.5,night);
    line(x+2,y-14,x+4,y-3,'#bd6739',2);
    line(x-2,y-14,x+1,y-15,brass,1.5);
  }
}

// Silk pulled to the right by one crosswind. The gilt knot, device, and two
// split ends follow the same bend. No seat marks are borrowed from the HUD.
const emblems = [
  'M0 -10L8 -6L6 3L0 9L-6 3L-8 -6ZM-1 -6V-2H-5V1H-1V5H1V1H5V-2H1V-6Z',
  'M-9 -6L0 1L9 -6L7 1L0 8L-7 1Z',
  'M0 -10L8 0L0 10L-8 0ZM0 -5L-4 0L0 5L4 0Z',
  'M3 -8C-4 -3 -2 5 8 4C0 13 -10 6 -8 -2Q-6 -9 3 -8Z',
  'M-9 -8L0 0L9 -8L7 4L0 9L-7 4Z',
  'M0 -10L3 -4L10 -5L6 1L8 8L0 5L-8 8L-6 1L-10 -5L-3 -4Z',
];
function standard(b, x, y, scale, index) {
  const { at, line, oval, path, poly } = b;
  at(x,y,scale, () => {
    oval(0,2,25,3.7,night);
    path('M-17 1L-13 -4H13L17 1Z','#855532',brass);
    line(0,0,0,-161,night,5);
    line(1.3,0,1.3,-158,brass,1.2);
    poly([0,-178,-5,-163,0,-154,5,-163],night);
    poly([0,-176,0,-155,5,-163],brass);
    oval(0,-153,4.4,4.4,night);
    oval(.8,-153,2.6,3.4,brass);
    path('M0 -148Q-13 -134 -4 -114T-16 -75Q5 -85 1 -103T5 -143Z', colours[index]);
    path('M0 -147Q-16 -128 -6 -115T-12 -75',null,brass,1.6);
    path('M0 -149Q24 -155 41 -144T90 -136L69 -124L87 -110Q66 -103 43 -112Q22 -123 0 -115Z',
      colours[index], '#492e336b', 1.5);
    path('M1 -146Q21 -152 41 -141T80 -134M2 -118Q22 -125 42 -115T79 -112', null, brass, 1.6);
    path('M32 -149Q48 -144 41 -112L54 -108Q64 -129 57 -137Z', '#1d18283d');
    path('M51 -139Q68 -130 89 -136L62 -129Z', '#ffdc9a70');
    path('M0 -140Q18 -144 11 -112L4 -87Q20 -107 18 -131L19 -139Z', '#1e263456');
    at(19, -134, 1, () => path(emblems[index], white));
    for (let j = 0; j < 3; j++) line(-7, -j*7, 7, -j*7, j%2 ? '#615342' : '#cf8a4a', 7);
    line(-6,-16,-6,1,brass,2);
  });
}

export function council(b) {
  const { at, glow, grove, line, path, rand, wash } = b;
  daybreak(b);
  riverlands(b);
  glow(574, 385, 475, 128, '#ffe9a455', '#ffd88400');
  for (const [i, x, y, s] of [[2,468,387,.75],[3,659,386,.76],[1,381,400,1.1],[4,741,400,1.12],[0,264,419,1.54],[5,853,422,1.55]]) {
    standard(b,x,y,s,i);
  }
  path('M0 467Q274 499 537 442L596 441Q826 517 1600 410V900H0Z',
    wash(443,654,'#798053','#92693b','#122933'));
  path('M533 442Q619 472 372 538L308 634L529 663Q536 547 732 529T603 442Z',
    wash(438,620,'#f1c571','#cc874b','#5b5246'));
  for (let i = 0; i < 640; i++) {
    const x = rand(0,1230), y = rand(482,667);
    line(x,y,x+rand(5,54),y+rand(-2,3), i%3 ? '#443a3544' : '#ffdf7a4d', rand(.9,3.2));
  }
  for (const [x,y,s] of [[637,468,.113],[674,477,.146],[712,488,.18],[765,503,.24],[813,512,.29]]) {
    horse(b,x,y,s,'#373542',brass,'#92392c',false);
  }
  path('M0 387Q229 489 566 595Q860 640 1143 420L1600 328V900H0Z',
    wash(391,653,'#414448','#353f40',night));
  for (let i = 0; i < 196; i++) {
    const x = rand(-20,1380), y = 603 - .00055*(x-600)**2;
    grove(x, y+rand(0,29), rand(8,62), i%3 ? night : '#2c4341');
  }
  path('M0 416Q205 504 422 510L562 605L349 651L0 573Z',wash(399,572,'#7f543c','#a87343','#393939'));
  for (let i=0; i<163; i++) {
    const x = rand(70, 450), y = 407 + x*.248 + rand(13,56);
    line(x,y,x+rand(2,29),y+rand(-.8,3), i%2 ? '#edbb7558' : '#62453e', 1.6);
  }
  for (const [x,y,s] of [[439,541,.4],[352,520,.5],[240,501,.59]]) {
    at(x, y, s, () => { b.c.scale(-1,1); horse(b,0,0,1,night,brass,'#263d67',false); });
  }
  path('M0 453Q542 728 935 538L1600 244V900H0Z', night);
  for (let i=0; i<109; i++) {
    const x = rand(0, 517), y = 472+x*.43-x*x*.00039 + rand(-8,13);
    grove(x,y,rand(8,46),night);
  }
}
