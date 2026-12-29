import { birds, cirrus, lake, ridge, stars } from './horizon.js';
import { mason, palm } from './citadels.js';

// 新月 · 星市。The long drop of the halter, the loaded frame and the
// leading merchant give the caravan a direction across the near dune.
function camel(b, x, y, s, ink, cloth, pace, rider) {
  const { at, oval, path, box, line } = b;
  at(x,y,s,() => {
    oval(-3,0,67,3,'#6f44377d');
    const left = pace ? 'M-33 -57L-26 -22L-14 -5L-21 0H-9L-9 -7L-21 -28L-20 -51M28 -56L24 -32L38 -8L35 -3L42 -3L29 -35L35 -59'
      : 'M-33 -57L-37 -22L-42 -12L-48 -11L-44 -8L-37 -10L-29 -24L-21 -55M29 -61L21 -39L10 -7L4 0H15L16 -8L27 -34L37 -54';
    path(left, ink);
    path('M-27 -57L-37 -31L-38 -7L-44 -1L-34 0L-34 -6L-31 -28L-17 -54 M26 -60L35 -33L34 -20L27 -5L22 -2L34 -2L39 -20L41 -34L35 -61Z',ink);
    path('M-39 -75Q-55 -66 -56 -78L-58 -97L-52 -101L-57 -108L-64 -104L-79 -100Q-87 -95 -80 -93L-65 -92C-61 -70 -62 -50 -38 -56Q-28 -47 -17 -53Q-7 -51 15 -55Q34 -46 40 -65Q46 -73 39 -80Q35 -86 18 -85Q5 -106 -13 -90Q-29 -87 -39 -75Z',ink);
    path('M-80 -99L-64 -103L-63 -100M-54 -77Q-53 -66 -41 -74M19 -85Q36 -88 44 -73L48 -46',null,'#f4cd88',1.5);
    path('M41 -77Q51 -65 48 -53L52 -46L44 -48L47 -54Q48 -65 42 -72Z',ink);
    line(-76,-100,-74,-93,cloth,2);
    oval(-68,-98,1,1,'#f4cd88');
    path('M-37 -77L-10 -92L21 -88L34 -78L22 -59H-27Z',cloth,'#d79b5c',1.2);
    box(-25,-81,36,19,ink);
    for (const u of [-23,-11,3]) box(u,-79,3,16,'#dd9964');
    if (rider) {
      path('M-19 -126L-14 -128L-7 -119L-10 -114L-3 -107L6 -88L-11 -90L-19 -68L-27 -66L-25 -70L-22 -97L-15 -104L-36 -97L-21 -110L-14 -114L-19 -121Z',ink);
      oval(-13,-124,7,5,ink);
      path('M-18 -126L-11 -131L-5 -126L-1 -116L12 -111L-4 -112L-13 -121Z',cloth);
      line(-34,-99,-71,-93,ink,1.4);
    } else {
      box(-26,-97,30,18,'#945236'); box(6,-96,24,15,ink);
      for (const u of [-22,-4,15,23]) box(u,-97,2,17,'#d99355');
    }
  });
}

function lamp(b, x, y, s) {
  const { at, line, box, path, oval, glow, wash } = b;
  const trim = '#d7a76a', ink = '#291d28';
  at(x,y,s,() => {
    for (let i = -352; i < -56; i += 8) {
      oval(0,i,2.7,5.2,trim);
      oval(0,i,1.5,3.6,ink);
    }
    glow(0,1,102,132,'#ffbd6ed0','#f09a3448','#ef541100');
    path('M0 -60L-17 -33L-27 -28L-22 -21V27L-28 35L-13 43L0 59L13 43L28 35L22 27V-21L27 -28L17 -33Z',ink,trim,1.7);
    for (const a of [-9,8]) {
      box(a-6,-22,13,48,wash(-19,26,'#b85927','#ffda72','#fff1b6','#f28c34'));
      path(`M${a-6} -23v14l6 -7 6 7v-14Z`,ink);
      path(`M${a-6} 26v-13l6 8 6 -8v13Z`,ink);
      path(`M${a} -4l5 7 -5 7 -5 -7Z`,null,'#6e351c',1.4);
    }
    for (const dir of [-1,1]) {
      line(0,-54,dir*10,-31,trim,1.1);
      line(0,53,dir*9,36,trim,1.1);
      for (let j = 0; j < 4; j++) oval(dir*(4+j*5),32,1.4,1.4,trim);
    }
    box(-24,-28,48,2,trim); box(-24,27,48,1.5,trim);
    oval(0,61,3,5,trim); line(0,63,0,77,trim,1.5);
    path('M-2 71L-7 93Q0 97 6 93L2 71Z','#b25332');
  });
}

export function crescent(b, portrait = false) {
  const { at, rand, box, path, poly, line, wash, glow, oval } = b;
  const ink = '#23283d', wall = '#875352', rim = '#ffc981', roof = '#74464a', gold = '#ffe1a4';
  const { block, village, windows } = mason(b,ink,wall,rim,roof);
  box(0,0,1600,900,wash(0,443,'#162441','#414568','#996776','#fcab6a','#ffda89'));
  glow(874,370,581,304,'#ffd68fce','#f7825500');
  stars(b,1600,203,318,'#ffe6c8');
  cirrus(b,225,118,'#ffc287',-.076);
  glow(744,144,193,195,'#ffe7c737','#ffceae00');
  path('M730 101A46 46 0 1 0 790 146A42 42 0 0 1 730 101Z','#ffeabe');
  birds(b,806,238,7,.56,'#473444');
  ridge(b,[0,149,229,257,387,249,447,276,548,273,585,313,681,343,728,316,783,343,937,354,1136,337,1262,293,1346,289,1457,235,1600,203],
    '#824f63',.34,'#ef9262',0,'#ffbc6c');
  path('M0 211Q396 324 625 362T1600 283V690H0Z',wash(293,394,'#583e50','#cd7653'));
  path('M289 325Q566 425 979 357L847 474L317 439Z','#955458');
  glow(729,368,206,83,'#ffd280bc','#fbac6800');
  function dome(x,y,s) {
    at(x,y,s,() => {
      block(0,0,126,92);
      windows(-49,-66,100,38,7,true,.65);
      box(-67,-97,134,12,wall);
      box(-67,-93,134,3,rim);
      path('M-57 -97Q-56 -131 -30 -141Q-7 -150 0 -171Q11 -152 35 -138Q58 -126 57 -97Z',
        wash(-170,-97,'#f5bd81','#fff0c4','#bd7465'));
      path('M0 -170Q11 -152 35 -138Q58 -126 57 -97H21Q35 -139 0 -170Z','#654660a8');
      line(0,-152,0,-187,ink,3);
      oval(0,-177,5,6,rim);
      oval(0,-185,3,3,rim);
      box(-64,-102,128,5,ink);
      for (let k = -54; k < 56; k += 9) box(k,-91,3,4,gold);
    });
  }
  function beacon(x,y,s) {
    at(x,y,s,() => {
      block(0,0,30,144);
      windows(-11,-118,22,19,2,true);
      block(0,-141,22,65);
      windows(-9,-198,18,16,2,true,.86);
      for (const [v,w] of [[-144,22],[-181,16],[-209,17]]) {
        box(-w,v,w*2,6,ink); box(-w,v,w*2,2,rim);
        for (let j = -w; j < w; j += 5) box(j,v-4,2,4,ink);
      }
      path('M-13 -210Q-14 -228 0 -236Q14 -228 13 -210Z',rim);
      line(0,-233,0,-251,rim,2);
      oval(0,-239,3,4,gold);
    });
  }
  village(504,387,810,-30,41,1.05,true);
  dome(908,377,.69); beacon(954,368,.97); dome(1211,362,.65);
  beacon(1258,359,.89);
  dome(1092,384,1.24);
  village(642,411,742,-7,31,1.13,true);
  dome(1013,390,.49); dome(1159,396,.6);
  beacon(1181,397,.99); beacon(831,398,.55);
  block(1100,418,132,97);
  path('M1051 418V374Q1051 347 1097 327Q1143 347 1143 374V418Z',ink,rim,3);
  path('M1068 418V386Q1068 357 1098 348Q1126 357 1126 386V418Z',wash(353,418,'#70424a','#f3a945'));
  glow(1092,397,61,54,'#ffc775c7','#ffa46600');
  for (let x = 557; x < 1300; x += rand(26,67)) {
    if (x < 883 || x > 1199) palm(b,x,430,rand(33,94),'#473747',rand(-.45,.45));
    else if (Math.abs(x - 1095) > 69) {
      box(x-30,388,68,36,wall);
      for (let i = -3; i < 4; i++) {
        const u = x+i*10;
        poly([u,378, u+8,378, u+13,391, u+1,391],i%2 ? '#b54434' : '#ffe0a0');
      }
      windows(x-25,398,56,12,4,true,.89);
    }
  }
  box(413,419,1061,21,'#ab6850');
  for (let j = 0; j < 118; j++) {
    const x = rand(466,1377);
    box(x,rand(422,434),rand(3,10),1.2, j%2 ? '#79444d' : '#b38162');
  }
  box(709,432,670,9,'#513541');
  lake(b,437,975,'#4a7475',ink,'#e9ad69');
  path('M0 334Q421 420 560 420T884 467Q471 445 0 537Z',wash(369,475,'#412e3e','#e89b5b'));
  path('M0 487Q273 401 723 483T1600 418V800H0Z',wash(458,645,'#ce7b49','#f1b465','#403043'));
  path('M0 499Q507 552 753 492T1600 501V665Q1390 528 950 591T0 576Z',wash(468,594,'#844a43','#e49953'));
  for (let i = 0; i < 215; i++) {
    const x = rand(277,1394), v = rand(488,588);
    line(x,v,x+rand(3,66),v-rand(2,9), i%2 ? '#ffbf763c' : '#46243b30',1.4);
  }
  palm(b,512,483,180,ink,-.21);
  palm(b,556,473,104,ink,.42);
  palm(b,1328,497,227,ink,-.38);
  path('M0 359Q395 416 688 550Q951 604 1239 531L1600 523V900H0Z',wash(523,690,'#6d3e42',ink));
  let lead;
  for (const [x,y,s,stride,person] of [[611,523,.36,0,0],[675,543,.49,1,1],[763,563,.67,0,0],[892,574,.91,1,1],[1039,567,.88,0,0]]) {
    if (portrait && x > 675) break;
    camel(b,x,y,s,ink,'#ae4431',stride,person);
    if (lead) path(`M${x-75*s} ${y-95*s}Q${x-92*s} ${y-57*s} ${lead[0]} ${lead[1]}`,null,ink,1.5*s);
    lead = [x+37*s,y-67*s];
  }
  glow(743,532,213,65,'#ffb86440','#f9774c00');
  ridge(b,[0,313,128,412,317,511,512,584,783,641,1000,633,1215,561,1412,475,1600,413],ink,.24);
  // A scalloped shop awning, close enough to see the silk tassels.
  path('M690 -5Q917 87 1147 18Q1431 194 1532 104L1453 424L1384 647H1600V-12Z','#191c30');
  path('M825 -5Q963 66 1147 18Q1296 113 1495 113M1510 123Q1370 103 1155 3',null,'#7c5042',6);
  path('M948 44Q1262 175 1539 146',null,'#2e2431',2);
  for (let i = 0; i < 31; i++) {
    const t = i/30;
    const x = 948 + 628*t - 37*t*t, y = 44 + 262*t - 160*t*t;
    oval(x,y,2,4,rim);
  }
  path('M1505 104Q1437 178 1449 357L1471 419L1486 368Q1517 304 1541 106Z','#583140');
  path('M1536 90Q1450 194 1459 365Q1495 226 1550 126Z','#783942');
  path('M1511 107Q1545 128 1600 94V650H1369Q1435 521 1443 430Q1494 394 1484 286Z',ink);
  path('M1494 332Q1434 406 1436 468L1472 402L1433 569L1463 581Z','#462638');
  path('M1432 412Q1465 392 1501 403M1434 421Q1465 401 1499 411',null,'#bd7044',4);
  lamp(b,1366,283,1.06);
  lamp(b,1321,194,.51);
}
