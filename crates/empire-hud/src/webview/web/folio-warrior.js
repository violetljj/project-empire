// Woodcut plates: a light edge, a midtone and deep ink, not polished metal.
// The mounted archer has a wider composition with the horse in full flight.
import { charger } from './folio-charger.js';
import { mountedArcher } from './folio-rider.js';

const dyes = {
  royal_longbowman: ['#5fa7bf','#205280','#10243e'],
  repeater_crossbowman: ['#55b5a6','#155865','#0c2a38'],
  frost_berserker: ['#a0bec5','#437288','#182d45'],
  eagle_scout: ['#76c2a0','#136863','#12363d'],
  imperial_camel: ['#78c8a6','#137260','#083238'],
  cataphract: ['#bf7789','#792658','#311938'],
  rail_maul: ['#d57d40','#89321c','#501f23'],
};

function brush(id,dye) {
  const ink='#121a27', coal='#2d2126', honey='#bd844b', lit='#ffd699', shade='#0c1829a3';
  const p=(d,f=ink,s='none',w=1.5)=>'<path d="'+d+'" fill="'+f+'" stroke="'+s+'" stroke-width="'+(f==='none'? w*.78 : w*.26)+'"/>';
  const l=(d,s=honey,w=1.6)=>p(d,'none',s,w);
  const cut=(d,f=ink,w=2.6)=>p(d,f,ink,w);
  const dot=(x,y,r,f=lit,s='none',w=1)=>'<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+f+'" stroke="'+s+'" stroke-width="'+w+'"/>';
  const n=(count,fn)=>Array.from({length:count},(_,i)=>fn(i)).join('');
  const at=(x,y,child,s=1,a=0)=>'<g transform="translate('+x+' '+y+') rotate('+a+') scale('+s+')">'+child+'</g>';
  const wind=child=>'<g class="fw-silk">'+child+'</g>';
  const ref=name=>'url(#fw-'+id+name+')';
  const paints={
    gilt:['#dfa25c','#966038','#50342e'], steel:['#bcaf8c','#405061','#1c293a'],
    hide:['#b4653d','#583533','#241f28'], skin:['#ffc075','#a85837','#573135'],
    cloth:dye, ruby:['#d97439','#9f3323','#5f2326'],
    midnight:['#3a4c60','#223045','#151f2e'], snow:['#edca98','#b38a6a','#4b4544'],
  };
  const defs=Object.entries(paints).map(([key,[edge,light,dark]])=>
    '<linearGradient id="fw-'+id+key+'" x2="84%" y2="57%">'+
    [edge,light,dark].map((color,i)=>'<stop offset="'+[0,.12,.48][i]+'" stop-color="'+color+'"/>'+
      '<stop offset="'+[.12,.48,1][i]+'" stop-color="'+color+'"/>').join('')+
    '</linearGradient>').join('');
  const {gilt,steel,skin,hide,cloth,ruby,midnight,snow}=Object.fromEntries(
    Object.keys(paints).map(k=>[k,ref(k)]));
  const hatch='#0b182850', scale='#1b2738';
  // Profile faces: temple at (0,0), chin y=28. Angled facets on the nose,
  // cheek and lip keep the eye legible even on a small secondary display.
  function face(beard=false) {
    return cut('M-22 -13L-22 0L-30 12L-23 14L-20 26L-9 30L-1 26L1 42L27 36L18 8L22 -13Z',skin)+
      p('M-22 -6L-21 4L-28 11L-20 10L-19 17L-14 15L-10 9L-4 5L-11 2',lit)+
      p('M-25 -3L-7 -1L-13 3L-23 4L-16 6L-4 5L3 0L-9 18L-8 10L-20 14L-15 9L-14 7L-24 6Z',coal)+
      dot(-18,4,1.3,lit)+p('M-22 18L-11 17L-18 20L-23 19Z')+
      p('M-16 27L-3 21L5 7L21 0L27 35L-1 37L-3 26L-9 29',shade)+
      (beard?cut('M-24 16L-15 13L-9 16L-1 12L4 3L12 7L10 28L-7 44L-7 38L-21 45L-19 39L-26 35L-23 31L-25 20L-17 23L-13 18Z',hide,1.5)+
        l('M-23 16L-17 15L-9 20M-24 25L-21 34M-14 23L-16 32L-13 29L-15 37M3 16L-5 32',honey,1.3):'');
  }
  function boss(x,y,s=1) {
    return at(x,y,p('M-7 -3L-1 -7L6 -6L3 -2L-3 -1L-6 5Z',honey),s);
  }
  function fist(x,y,s=1,a=0) {
    return at(x,y,cut('M-15 -12L-6 -18L10 -15L17 -2L12 11L-3 16L-15 10L-17 0Z',hide)+
      p('M-14 -11L-8 -15L6 -13L1 -9L-12 -6L-14 4L-8 11L-14 9',honey)+
      l('M-13 -5L-1 -6L7 -2M-15 1L0 0M-13 7L-2 7',coal,2.4)+
      cut('M7 3L-3 -3L0 -8L11 -7L16 1L12 7',hide,1.4)+l('M-2 -5L1 -7L10 -6',lit),s,a);
  }
  return {p,l,cut,dot,n,at,wind,defs,face,boss,fist,ink,coal,honey,lit,shade,gilt,steel,skin,hide,cloth,ruby,midnight,snow,hatch,scale};
}

// Broad planted stance. The archers lean back, the two heavy infantry lunge
// onto the leading leg. Boot toes mark the common ground line at 452.
function stance(b,armored=false) {
  const {p,l,cut,at,n,midnight,hide,steel,ink,lit,honey,hatch,gilt}=b;
  function boot(x,y,a) {
    return at(x,y,cut('M-20 -19L12 -22L22 -6L10 31L12 55L6 66L12 81L10 94L-11 96L-35 100L-52 97L-49 88L-27 79L-17 65L-19 42L-24 27L-23 10L-29 0Z',armored?steel:hide)+
      p('M-14 7L5 -7L13 2L4 30L8 52L-11 64L-6 35L-16 18',hatch)+
      p('M-50 96L-14 87L4 69L10 82L10 94L-16 96L-38 101Z')+
      p('M-28 -4L10 -11L16 -4L9 5L-18 15Z',gilt,ink)+
      l('M-22 14L-20 30L-14 46L-16 64M-26 79L-47 89L-50 95',honey,2.5)+
      l('M-16 60L8 55M-19 68L6 64M-28 81L-14 84',honey)+
      (armored?p('M-20 16L-9 13L-9 43L-14 55Z',lit):n(3,i=>at(0,i*10,l('M-20 17L9 27M-19 22L11 14',honey,1.3)))),1,a);
  }
  return cut('M235 241L285 234L324 287L352 332L351 364L306 371L254 316L214 288Z',midnight)+
    p('M246 281L299 295L308 331L333 337L311 346L318 363L253 312Z',hatch)+
    boot(340,347,-12)+
    cut('M180 236L252 271L219 313L181 347L161 374L123 355L124 323L145 291Z',midnight)+
    p('M138 331L152 324L160 311L159 326L191 314L161 344L151 337Z','#617581')+
    l('M172 260L139 304L128 332L131 349',honey,3)+boot(146,350,4);
}

function longbow(b) {
  const {p,l,cut,dot,at,n,wind,face,boss,fist,ink,honey,lit,shade,steel,hide,gilt,cloth,midnight,hatch,scale}=b;
  const cape=wind(cut('M228 121Q279 104 334 149Q379 185 435 165L420 181L457 171Q430 210 374 203L405 218Q363 229 337 208Q379 267 443 265L427 274L458 281Q392 312 310 265Q348 339 415 335L397 347Q367 363 311 333L232 252Z',cloth)+
    p('M248 130Q292 115 332 159T423 174Q380 206 330 172L350 198Z','#417399')+
    p('M261 160Q333 230 388 216Q355 224 334 211Q378 267 442 265Q388 279 305 234L328 266L287 259Z',shade)+
    p('M311 258Q360 289 414 285Q385 293 328 275Z',hatch)+
    l('M277 124Q306 127 344 157T432 166M331 211Q381 265 443 265M307 325Q355 359 404 341',honey,2.6));
  const bow=cut('M137 14Q81 56 67 155Q17 343 77 410L86 419Q40 318 79 157Q90 63 142 20Z',hide,2)+
    l('M136 16Q81 57 67 155M61 181Q24 337 77 410',lit,3)+
    n(4,i=>at(0,9*i,l('M67 136H78',honey,3)))+
    l('M138 17L207 145L82 413',ink,3.4)+l('M138 17L207 145L82 413',lit,1.6);
  return cape+stance(b)+
    at(261,231,cut('M-17 18L-10 -74L22 -76L22 17Z',hide)+
      n(5,i=>at(-8+i*7,-67-i%3*11,l('M0 -9V-40',lit,2)+p('M0 -21L-5 -26L-6 -45L1 -40L5 -45L5 -26Z',steel,ink,1)))+
      l('M-10 -72H21M-12 -64H21',honey,3),1,41)+
    cut('M204 134L244 127L274 151L276 189L261 229L298 282L247 309L217 263L188 310L142 280L194 226L195 192L179 155Z',cloth)+
    p('M202 140L223 139L244 190L229 223L252 282L220 256L205 214L189 186Z',scale)+
    p('M269 171L241 206L262 205L244 244L277 288L257 229Z',shade)+
    l('M214 149L207 175L213 210M164 287L185 301L210 248M226 258L249 300L289 279',honey,2.4)+
    p('M192 219L263 217L264 238L184 241Z',hide,ink)+boss(212,230,.83)+
    cut('M211 141L171 138L123 140L83 137L81 163L142 172L183 176L205 182Z',midnight)+
    p('M89 134L136 136L138 174L88 166Z',steel,ink)+
    l('M95 136L130 139L132 170M101 167L96 138M148 143L175 141L195 145',lit,2)+
    bow+at(210,100,face(true)+
      cut('M-38 -5L-28 -15Q-20 -51 14 -40Q35 -35 32 -5L47 9L6 9Z',steel)+
      p('M-27 -17L29 -12L34 -3L-32 -9Z',cloth,ink)+
      l('M-32 -10L29 -3M-37 -6L42 8M-18 -20Q-12 -37 4 -41',lit,2.8)+
      p('M3 -12L-4 -19L3 -31L9 -19Z',gilt)+
      wind(p('M9 -37Q18 -71 57 -58Q81 -47 94 -61Q83 -43 57 -46L71 -38Q50 -32 33 -44Q18 -50 9 -37',cloth,ink)+l('M11 -42Q21 -66 56 -56',lit,2)),1.1,-3)+
    cut('M228 137Q266 123 287 140L334 148L324 178L273 195L229 176Z',scale)+
    cut('M276 129L325 135L348 151L341 169L325 176L287 165Z',cloth)+
    p('M254 132L300 130L296 169L252 158Z',steel,ink,2)+
    n(3,i=>at(i*11,i,l('M261 132L259 157',honey,2)))+boss(322,153,.7)+
    l('M34 145H210',ink,6)+l('M34 144H210',lit,2.4)+
    p('M12 145L45 136L39 145L45 152Z',steel,ink,2)+
    p('M169 144L178 138H201L194 144L202 151H178Z',gilt,ink)+
    p('M212 137L257 126L281 149L211 159Z',midnight)+fist(72,151,.96)+fist(207,145,.93,-21)+dot(14,145,2,lit);
}

function wolf(b) {
  const {p,l,cut,dot,n,at,wind,boss,fist,face,ink,coal,honey,lit,snow,skin,hide,gilt,cloth,midnight,hatch,steel,shade}=b;
  function axe(x,y,a,s) {
    return at(x,y,cut('M-7 -23L6 -23L8 192L12 205L7 214H-8L-12 207L-7 194Z',hide)+
      l('M-4 -18L-4 193',honey,2.5)+n(8,i=>at(0,158+i*6,l('M-8 3L8 -2',coal,3)))+
      cut('M-58 -40Q-35 -13 6 -17L31 -27L25 12L9 9Q-22 10 -24 60Q-62 40 -70 2Z',steel)+
      p('M-58 -40Q-55 27 -24 60Q-57 41 -70 2Z',lit)+
      p('M-49 -22Q-26 -8 14 -12L24 -18L18 5Q-15 -1 -28 40L-27 25L-36 31Z',midnight)+
      l('M-53 -24Q-47 14 -28 42M-40 -10L-31 13L-26 0L-36 -4L-21 -5L-15 4L-8 -1',lit,1.7)+
      p('M-7 -18L6 -18L8 15L-8 15Z',gilt,ink)+boss(-1,-1,.67),s,a);
  }
  const mantle=wind(cut('M193 107Q268 58 332 136L312 131Q346 162 383 165L358 178L410 188L391 199L418 210L363 218L409 241L380 248L396 264L348 257L386 298L341 285L361 313L306 293L309 315L232 248Z',cloth)+
    p('M247 106Q308 131 334 169L327 152L374 186L356 188L400 205L327 197L388 230L337 219L375 251L300 229Z',hatch)+
    l('M264 99Q300 105 323 132M336 158L370 170M336 272L378 293M358 248L385 258',lit,2));
  const pelt=at(-4,0,cut('M-27 -17L7 -20L30 -6L18 3L22 15L6 8L-5 21L-11 11L-27 17L-22 5L-36 4Z',snow)+
    p('M-26 -6L-1 -10L-10 -1L9 -8L1 7L-7 1L-17 9L-13 -1Z',midnight)+
    l('M-26 -14L4 -18L23 -8',lit,2));
  return mantle+stance(b)+at(145,344,pelt)+at(337,341,pelt,1,-12)+
    cut('M180 133Q153 128 142 148L122 193L108 202L116 239L143 235L168 192L193 166Z',skin)+
    p('M154 171Q150 193 130 203L137 215L178 177Z',shade)+
    p('M104 210L123 181L157 200L132 243Z',hide,ink,2)+
    n(3,i=>at(-i*5,i*9,l('M122 183L154 201',honey,3)))+
    cut('M195 95Q167 116 157 163L173 189L173 209L191 238L180 265L267 258L261 213L294 132Z',skin)+
    p('M157 160L191 151L190 131L211 150L260 146L237 167L208 173L195 164L193 177L169 182Z',lit)+
    p('M166 181L193 178L195 170L207 179L249 159L264 157L250 193L210 209L242 202L208 232L197 213L192 191L200 193L202 183Z',shade)+
    p('M168 148L183 149L191 171L181 166L184 173L174 171L180 165Z M235 159L212 167L204 156L215 161L234 151Z',midnight)+
    cut('M248 123L267 136L194 242L180 219Z',hide)+l('M252 126L183 219M263 138L195 236',honey,2)+
    n(6,i=>dot(244-i*8,150+i*12,2,lit))+
    cut('M192 228L264 211L295 256L330 285L310 284L328 301L259 276L267 297L226 281L189 324L137 292Z',cloth)+
    p('M171 265L149 290L184 307L228 254L203 266L187 290L182 283L180 298L164 291Z',midnight)+
    p('M224 240L265 289L256 268L315 297L293 279L303 278L260 237Z',hatch)+
    l('M141 290L188 317L227 268L257 284M155 288L188 308L202 291',honey,2.4)+
    p('M177 220L261 210L267 230L182 245Z',hide,ink,2)+boss(202,231)+
    n(5,i=>at(231+10*i,216-2*i,p('M0 7L4 33L11 5Z',snow,coal)))+
    cut('M271 125Q303 119 316 145L320 163L333 169L342 203L360 228L334 256Q306 234 300 212L289 198L267 192L247 161Z',skin)+
    p('M289 167L303 159L310 183L333 173L310 188L312 206L289 192L264 176Z M326 181L332 193L328 199L324 192Z',shade)+
    p('M297 210L341 186L355 225L324 248Z',hide,ink,2)+
    n(3,i=>at(6*i,8*i,l('M300 211L341 190',honey,3)))+
    cut('M144 124L166 100L210 88Q270 61 315 121L306 119L333 145L309 141L320 153L298 149L305 168L282 155L285 170L262 156L254 170L238 144L235 158L209 133L202 144L175 134L163 144L164 133L139 152L149 133L124 142Z',snow)+
    p('M147 126L177 104L159 125L171 122L152 136Z M237 100L271 111L259 101L300 128L275 119L303 144L278 134L278 146L255 125L261 151L232 126Z',midnight)+
    p('M220 110L265 116L254 106L281 122L272 122L289 138L258 123L269 144L235 124Z',hatch)+
    boss(253,149,1.2)+
    at(177,96,face(true)+
      p('M-19 34L-12 71L-5 60L-3 78L11 61L11 68L23 35L19 12L10 12L-10 33Z',hide,coal,2)+
      l('M-18 36L-11 60L-9 44M-7 37L-3 55L4 38L2 67M9 32L9 49',honey,1.6)+
      cut('M-48 -13L-23 -24Q-5 -53 18 -43L40 -62L36 -38L49 -20L64 -13L53 -8L67 5L44 3L57 25L31 12L41 33L18 21L3 -5L-26 -6L-40 -1Z',snow)+
      p('M-48 -14L-38 -17L-34 -11L-42 -6Z M18 -33L35 -55L27 -32Z M-22 -26L5 -29L-5 -15L-21 -20Z')+
      dot(-11,-22,3,lit)+p('M-34 -3L-31 10L-27 -5Z M-5 -6L2 13L7 -5Z',lit,coal)+
      p('M0 -10L20 -21L28 -9L18 -12L36 5L20 0L28 16L13 5Z',cloth)+
      l('M-39 -16L-23 -25L-10 -37L7 -41M16 -30L36 -55',lit,2),1.12,4)+
    axe(76,113,-14,.93)+fist(105,229,.96,-14)+
    axe(398,79,19,1.24)+fist(342,237,1.14,18);
}

function repeater(b) {
  const {p,l,cut,n,at,wind,face,boss,fist,ink,lit,honey,gilt,hide,steel,cloth,midnight,ruby,scale,hatch}=b;
  const helmet=at(244,111,face()+
    wind(cut('M0 -24Q4 -86 33 -80Q65 -76 71 -52Q95 -23 114 -37Q97 -14 65 -27L79 -14Q56 -11 43 -41Q24 -61 17 -26Z',ruby)+
      p('M15 -49Q22 -89 65 -56Q27 -74 23 -41Z','#eb7840')+
      l('M14 -59Q33 -97 65 -55M61 -50Q78 -19 110 -34',honey,2.2))+
    cut('M-37 -7L-30 -17Q-21 -46 2 -46Q33 -43 34 -5L52 34L25 30L18 44L5 33L-4 -6Z',midnight)+
    p('M6 -8L32 -13L48 30L27 26L14 38Z',scale,ink)+
    p('M-21 -14L-13 -35L1 -44L-6 -23Z M-5 -44L5 -59L13 -43Z',gilt,ink)+
    p('M-45 -2L-36 -15L30 -17L35 -10L-14 -6L-12 4Z',gilt,ink)+
    p('M-15 14L-3 7L-4 19L1 29L-17 36L-19 25L-12 24Z')+
    l('M-24 -18Q-17 -36 -1 -43M10 -5L17 29M17 8L41 3M5 -6L32 -10',honey,2)+boss(7,-13,.66),1.13,3);
  const legs=cut('M183 273L243 294L207 352L159 351L130 412L137 443L63 444L61 436L98 413L90 342Q92 295 128 289Z',midnight)+
    p('M104 309L154 302L162 342L124 420L94 414L91 364Z',steel,ink,2)+
    p('M104 339L138 351L122 407L101 396Z',scale,ink)+
    p('M97 331L127 345L150 327L134 293L108 298Z',cloth,ink,2)+boss(120,316)+
    l('M92 348L97 409L68 436M95 399L127 407M92 415L132 424M108 424L102 433L76 439',honey,2.8)+
    cut('M239 297L307 269L332 335L328 385L398 372L417 366L437 383L435 439L425 443L402 409L301 442L267 441L240 409Z',midnight)+
    p('M329 386L402 368L409 404L324 433L316 410Z',steel,ink,2)+
    p('M332 393L384 383L390 402L332 424Z',scale,ink)+
    l('M388 379L396 408M395 376L404 406M413 376L417 403L429 435M318 385L319 428',honey,2.6)+
    cut('M244 394L272 370L301 375L323 412L311 439L263 444L241 425Z',cloth)+
    p('M240 396L270 370L298 379L278 387L266 410L244 421Z',gilt,ink)+boss(289,411,1.24);
  const cloak=wind(cut('M250 153Q289 132 334 171T448 195L420 209L456 208Q416 233 394 228L412 239L389 238L425 261L410 262L460 294Q428 298 395 282L421 325L410 321L434 348Q354 361 306 298L271 314Z',cloth)+
    p('M279 151L339 185L320 168L373 197L363 197L400 210L348 198L382 221L319 188Z','#59ad9e')+
    p('M289 179L341 214L336 203L415 271L373 257L400 302L365 276L390 319L323 277Z',hatch)+
    l('M285 148Q307 148 346 177Q390 210 440 196M405 321L423 343Q382 349 335 318',honey,2));
  const bow=at(13,164,
    cut('M38 -15L303 -7L335 -14L348 11L285 24L253 10L42 20Z',hide)+
    p('M48 -9L278 -6L276 7L45 6Z',gilt,ink)+
    p('M273 0L337 -7L339 3L300 11Z',steel,ink)+
    cut('M130 -61L191 -61L208 -10L111 -10Z',hide)+
    p('M119 -56L131 -63L192 -63L196 -55L186 -48L115 -47Z',gilt,ink)+
    n(3,i=>at(0,i*11,
      p('M0 -39L27 -44L24 -40L118 -42L118 -36L25 -37L28 -33Z',steel,ink,1.8)+
      p('M134 -44H186V-36H130Z',midnight,ink)+l('M13 -39H118M143 -40H171',lit,1.8)))+
    l('M68 -70L224 -5L44 88',ink,4)+l('M68 -70L224 -5L44 88',honey,1.8)+
    cut('M68 -72Q101 -56 78 -17L72 4Q92 53 43 89L34 92Q62 55 54 29L47 5Q78 -49 64 -63Z',midnight)+
    l('M69 -66Q91 -43 62 4Q84 46 42 84',lit,3)+
    p('M43 -14L81 -14L77 20L40 17Z',gilt,ink)+boss(60,3,.83)+
    l('M196 -9L229 -43L270 -40L297 -23',ink,12)+l('M196 -9L229 -43L270 -40L297 -23',gilt,7),1,12);
  return cloak+legs+
    cut('M225 139L283 130L322 172L300 239L353 321L241 367L210 300L194 343L121 285L201 247L212 194Z',scale)+
    p('M236 140L199 236L181 276L130 289L190 334L231 255L255 357L322 330L278 257L270 159Z',cloth,ink)+
    p('M215 256L300 238L306 262L196 273Z',hide,ink,2)+boss(233,263)+
    l('M209 278L189 332L139 294M253 273L269 346L338 319L308 271',honey,3)+
    p('M203 198L131 194L125 226L206 246L227 215Z',midnight,ink,2)+
    helmet+
    cut('M277 146L315 139L352 192L353 243L336 254L295 211L281 184Z',scale)+
    cut('M259 147L287 130L316 139L341 178L301 179Z',cloth)+
    l('M264 149L292 138L312 144L332 173L297 173M292 180L346 184',honey,2.6)+boss(302,155,.9)+bow+
    cut('M349 215L364 241L355 261L300 251L265 239L261 208L308 220Z',midnight)+
    p('M278 209L329 219L323 258L271 244Z',scale,ink)+
    l('M277 211L320 219L316 257M282 210L276 246M298 217L292 250',honey,2.6)+
    fist(128,205)+fist(264,224,1.1,5);
}

function eagle(b) {
  const {p,l,n,at,dot,cut,wind,face,boss,fist,lit,honey,skin,gilt,hide,midnight,ink,cloth,ruby,steel,snow,hatch}=b;
  const fan=wind(n(12,i=>at(234+i*2,110+i*3,
      cut('M0 0Q-15 -63 1 -106L9 -81L6 -72L11 -76Q22 -41 0 0Z',i%3===0?ruby:cloth,1.8)+
      p('M-6 -80L8 -72L11 -67L-7 -74Z M-8 -65L12 -57L13 -49L-7 -57Z',snow)+
      l('M0 -1L1 -93',honey,1.4),0.94+i*.022,14+i*9)));
  const sandals=cut('M203 286L253 283L301 339L392 329L443 351L460 406L447 413L415 375L348 390L280 398L257 375L210 333Z',skin)+
    p('M293 348L309 339L381 332L408 375L349 394L306 390Z',cloth,ink)+
    l('M319 344L328 390M350 339L361 386M394 331L417 374L439 350L459 406',gilt,5)+
    cut('M175 227L240 291L208 344L153 367L115 428L120 442L106 450L44 451L41 441L79 421L112 340Z',skin)+
    p('M134 334L177 312L209 339L145 367L118 417L97 421Z',hatch)+
    cut('M101 347L144 328L168 353L147 371L120 419L77 406Z',cloth)+
    l('M44 445L115 442L111 425L75 417M102 354L146 370M81 399L123 414M91 377L126 392M133 371L92 390M102 365L125 407',gilt,4)+boss(131,353,.88);
  const shield=at(337,240,
    n(9,i=>at(-56+i*14,48,p('M-6 0L-5 74L0 90L7 68L6 2Z',i%2?ruby:cloth,ink)+l('M1 14V70',honey,1.6),1,16-i*3))+
    dot(0,0,87,gilt,ink,3)+dot(0,0,77,cloth,ink,2)+
    n(12,i=>at(0,0,p('M-8 -74L0 -55L8 -74L0 -68Z',gilt,ink),1,i*30))+
    dot(0,0,51,ink,gilt,3)+
    p('M-35 -32L0 -7L35 -32L19 -4L39 -12L20 16L9 14L0 37L-11 11L-27 10L-44 -13L-17 -4Z',gilt)+
    p('M0 -26L13 -9L0 12L-12 -9Z',ruby,lit,2)+dot(0,-8,5,lit));
  const macuahuitl=at(77,160,
    cut('M-7 185L-5 83L-20 65L-18 -80L4 -92L21 -83L21 72L7 82L9 184Z',hide)+
    n(6,i=>at(0,i*24-77,p('M-17 2L-29 1L-30 22L-19 20Z M17 2L31 -1L30 22L18 21Z',midnight,ink,2)+
      l('M-28 18L-28 4L-20 3M21 4L29 2',lit,1.8)))+
    l('M-11 -74V59L0 74L12 60V-78L3 -83L-10 -74M-9 130L9 121',gilt,3)+
    n(4,i=>boss(0,i*33-54,.75)),1,-16);
  return fan+sandals+
    cut('M214 101L258 121L276 156L241 230L294 294L244 323L199 279L177 301L141 272L180 225L170 171Z',skin)+
    p('M173 160L243 144L225 185L204 193L190 181L176 185Z',lit)+
    p('M204 192L255 154L246 191L212 210L239 202L237 224L183 228L199 219L183 208L210 205Z',hatch)+
    p('M181 218L234 210L278 273L258 307L235 289L238 312L140 271L158 245Z',ruby,ink,2)+
    p('M171 230L223 235L195 333L167 310L144 284Z',cloth,ink,2)+
    l('M176 248L214 258L202 289L162 271L188 280L193 271M157 284L192 315L200 303M179 220L241 213',gilt,5)+boss(190,232)+
    cut('M200 128L174 136L145 185L114 203L91 224L123 247L174 210L191 173Z',skin)+
    p('M92 206L127 187L144 227L111 242Z',cloth,ink,2)+
    l('M100 204L127 230M110 194L134 222M156 167L178 187',gilt,4)+
    p('M185 123L204 105L277 119L259 161L191 175L168 151Z',gilt,ink,2)+
    p('M198 120L215 131L242 119L261 144L197 160L182 147Z',cloth,ink)+boss(220,161,1.18)+
    at(202,96,face()+
      cut('M-26 -4L-36 -26L-13 -46L22 -44L37 -27L47 -25L37 -18L51 -11L40 -9L45 13L29 9L29 26L9 13L-1 -7Z',snow)+
      p('M-43 -26Q-68 -17 -51 11L-45 -4L-24 -6L-10 -17L-29 -32Z',gilt,ink,2)+
      p('M-27 -35L4 -31L-6 -16L-24 -22Z M9 -26L34 -22L20 -15L37 -9L20 -8L31 4L12 -3Z')+
      dot(-12,-25,4,honey)+dot(-12,-25,2,ink)+
      p('M-15 7L-5 4L1 12L-20 13Z',cloth)+boss(11,9,.77)+
      l('M-45 -25L-31 -34M-22 -38L-11 -43H19',lit,2.4),1.07,-4)+
    shield+macuahuitl+fist(95,223,1,-9);
}

function maul(b) {
  const {p,l,n,dot,cut,at,wind,fist,boss,lit,honey,ink,shade,midnight,steel,gilt,cloth,hide,hatch,scale}=b;
  const hammer=at(107,108,
    cut('M-13 -67H12V300L17 315L8 334H-9L-16 315L-12 291Z',hide)+
    p('M-6 -38H5V307H-6Z',gilt)+
    n(16,i=>at(0,75+i*14,l('M-12 0L14 -7',ink,6)))+
    cut('M-86 -50L-55 -35L-26 -39L-20 -49L22 -50L25 -37L59 -38L78 -50L87 -38L87 40L75 53L54 37L24 38L19 51H-23L-29 36H-52L-84 50L-93 43V-42Z',steel,3.5)+
    p('M-89 -40L-76 -45L-68 -36V33L-84 44L-89 41Z M84 -41L73 -36V42L84 34Z',midnight,ink)+
    p('M-61 -35L-30 -33L-29 34L-56 35Z M27 -32H61L57 31L22 37Z',midnight,ink)+
    p('M-24 -44L16 -48L20 46L-17 48Z',cloth,ink,2.6)+
    n(4,i=>at(0,i*14-22,p('M-56 -4L-39 1V6L-56 3Z M32 2L52 -4L53 4L31 7Z','#ffbe4f')))+
    l('M-86 -45L-51 -32L-25 -36M-80 -38V36M-14 -46L-13 43M27 -32L59 -33L76 -44M-74 40L-59 34',lit,3.6)+
    boss(0,1,1.77)+boss(0,315,1.26),1,-51);
  const apron=cut('M172 170L201 117L296 127L339 187L290 246L368 318L291 346L234 302L227 340L116 295L164 242Z',midnight)+
    p('M198 195L229 237L240 268L297 319L346 313L291 335L224 279L216 324L130 293L181 238Z',cloth,ink,2.6)+
    p('M211 240L199 304L149 287L181 251Z M234 250L297 270L342 309L301 321Z',hatch)+
    l('M175 258L149 289L205 309L213 267M250 278L297 324L343 314',gilt,3.7)+
    p('M157 149L212 128L294 151L319 198L279 230L190 237L158 192Z',steel,ink,3)+
    p('M167 153L206 130L239 179L290 151L311 196L273 224L199 229Z',scale,ink)+
    p('M172 177L199 195L219 179L265 156L284 163L232 198L208 221Z',gilt,ink,2)+
    p('M162 230L283 218L300 251L177 270Z',hide,ink,3)+
    n(6,i=>dot(181+i*17,250-i*2,4,gilt,ink,1.5))+boss(211,246,1.2);
  const helm=cut('M183 64L206 45L254 43L285 67L292 118L274 141L231 163L186 136L177 96Z',midnight,3)+
    p('M177 97L190 61L225 45L239 50L259 86L247 102L228 97L199 95Z',steel,ink,2.6)+
    p('M203 86L225 49L238 49L231 85Z',gilt,ink,2)+
    cut('M165 88L212 81L260 86L230 128L224 150L186 137L178 108Z')+
    p('M175 100L189 97L194 104L216 98L229 98L192 115Z','#fc7e34')+
    l('M181 101L191 106L221 101',lit,3)+
    p('M180 116L199 108L229 112L245 136L214 157L186 138Z',steel,ink,2.3)+
    n(4,i=>at(189+i*10,118+i,l('M0 0L8 17',ink,5)))+
    p('M230 103L257 77L276 91L263 150L236 158L245 131Z',hide,ink,2)+boss(253,109,1.05)+
    l('M170 89L211 83L249 87M184 80L191 61L215 48L252 46',lit,3.2);
  return wind(cut('M275 126Q335 95 382 141Q411 166 453 132Q443 167 390 165L441 177Q413 187 375 170Q406 213 455 211L420 224Q393 227 332 185Z',cloth)+
    l('M286 124Q347 102 383 143Q417 166 446 142',honey,2.7))+
    stance(b,true)+apron+
    cut('M140 124L193 141L169 227L115 243L91 216L102 172Z',steel)+
    p('M161 141L171 180L129 213L91 200L106 169Z',scale,ink,2)+boss(128,185,1.1)+
    helm+
    cut('M270 140L300 110L345 119L386 177L370 217L320 224L285 193Z',steel,3)+
    p('M280 149L309 119L344 130L374 177L351 192L306 185Z',midnight,ink,2)+
    p('M300 145L321 130L346 149L331 148L344 168L327 160L325 178L306 153Z',gilt)+
    l('M281 143L303 115L341 124L372 168M298 186L350 200L378 186',lit,3.5)+
    cut('M319 197L365 213L387 257L367 297L310 310L283 263Z',scale)+
    p('M340 221L364 209L390 254L363 285L349 274L340 245Z',cloth,ink,2)+
    p('M291 235L340 226L356 272L306 299L276 260Z',steel,ink,3)+
    l('M297 236L316 288M311 231L330 278M330 230L345 268',honey,4)+
    hammer+fist(178,165,1.32,-40)+fist(291,259,1.47,-39);
}

export function warrior(model) {
  if (model==='steppe_mangudai') return mountedArcher();
  if (!Object.hasOwn(dyes,model)) return '';
  const b=brush(model,dyes[model]);
  const draw={royal_longbowman:longbow, repeater_crossbowman:repeater, frost_berserker:wolf, eagle_scout:eagle, rail_maul:maul}[model];
  const art=draw?draw(b):charger(b,model);
  return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 480 480" aria-hidden="true" stroke-linejoin="round" stroke-linecap="round">'+
    '<defs>'+b.defs+'</defs><style>@media(prefers-reduced-motion:no-preference){.fw-silk{transform-box:fill-box;transform-origin:left center;animation:fw-sway 3.6s ease-in-out infinite alternate}@keyframes fw-sway{to{transform:skewY(-3deg) scaleX(.985)}}}</style>'+art+'</svg>';
}
