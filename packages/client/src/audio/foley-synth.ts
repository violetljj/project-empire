import type { TurretUpgradeId } from '@empire/contracts';
import { FoleyVoices, BELL, STEEL } from './foley-voices.js';
import { buildingFoley, unitFoley } from './building-foley.js';

type Work = 'wood' | 'mine' | 'food' | 'build';
type Hit = 'sword' | 'arrow' | 'siege';
type TacticalCallout = 'charge' | 'brace' | 'stakes' | 'wall_breach' | 'ambush';
export type ProjectileRelease = 'arrow' | 'bolt' | 'spear';
export type BeastVoice = 'wolf' | 'bear' | 'lion' | 'boar';
export type GunpowderSound = 'matchlock' | 'petard' | 'greek_fire' | 'water_hit' | 'raft_blast';

const CHARTER_BELL = [[1, 1, 1.46], [2, .42, 1.02], [2.006, .18, .83], [2.98, .22, .61], [4.17, .094, .37]] as const;
const PROMOTION_CALLS = [
  [1, 1.333],
  [1, 1.25, 1.5],
  [1, 1.333, 1.5, 2],
] as const;
const RELEASE_INTERVAL = { arrow: .14, bolt: .16, spear: .18 } as const;
// The chest fundamental, its rise and fall, the breath formant and the length of each call.
const BEAST_CALLS = {
  wolf: { low: 197, peak: 374, end: 226, formant: 1230, duration: .72 },
  bear: { low: 55, peak: 77, end: 39, formant: 405, duration: .69 },
  lion: { low: 82, peak: 145, end: 59, formant: 790, duration: .79 },
  boar: { low: 119, peak: 157, end: 77, formant: 965, duration: .20 },
} as const;

export class FoleySynth extends FoleyVoices {
  playProjectileRelease(kind: ProjectileRelease): void {
    this.cue('release-' + kind, RELEASE_INTERVAL[kind], (t, p) => {
      if (kind === 'arrow') {
        this.pluck(t, 475 * p, .081, .12);
        this.timber(t + .005, 204 * p, .041);
        this.friction(t + .017, .087, 3400, 1250, .078, 'bandpass', .013);
      } else if (kind === 'bolt') {
        this.friction(t, .022, 5150, 2800, .14, 'highpass');
        this.modes(t, 1370 * p, .023, STEEL);
        this.pluck(t + .008, 710 * p, .088, .071);
      } else {
        this.friction(t, .17, 490, 1970, .16, 'bandpass', .056);
        this.tone(t + .041, 152 * p, .11, .052, 78 * p);
      }
    });
  }

  playBeastSnarl(kind: BeastVoice): void {
    this.cue('beast-snarl', 1.2, (t, p) => {
      const { low, peak, end, formant, duration } = BEAST_CALLS[kind];
      const crest = duration * .32;
      this.tone(t, low * p, crest + .022, .13, peak * p);
      this.tone(t + crest, peak * p, duration - crest, .13, end * p);
      this.friction(t, duration, formant, formant * .38, kind === 'wolf' ? .07 : .21, 'bandpass', crest * .45);
      if (kind === 'boar') this.friction(t + .22, .12, 1430, 540, .14, 'bandpass', .012);
      else this.tone(t + crest, peak * p * 2.04, duration * .53, .049, end * p * 1.97);
    });
  }

  playUnitFall(heavy = false, pan?: number, gain?: number): void {
    this.cue('unit-fall', .26, (t, p) => {
      this.tone(t, (heavy ? 104 : 136) * p, heavy ? .35 : .19, heavy ? .17 : .10, (heavy ? 40 : 66) * p);
      this.friction(t, heavy ? .23 : .12, 780, 168, heavy ? .19 : .11, 'lowpass');
      this.modes(t + .036, (heavy ? 435 : 924) * p, heavy ? .066 : .025, STEEL);
    }, pan, gain);
  }

  playChatChime(code?: string): void {
    this.cue('chat', .22, (t, p) => {
      switch (code?.trim()) {
        case '11':
          for (const [beat, hz] of [314, 387, 338].entries()) {
            this.tone(t + beat * .128, hz * p, .106, .081, hz * .74 * p);
            this.friction(t + beat * .128, .064, 1040, 460, .043);
          }
          break;
        case '14':
          this.horn(t, 329.63 * p, .14, .091);
          this.horn(t + .17, 440 * p, .22, .103);
          break;
        case '21':
          for (const [beat, offset] of [0, .10, .20, .39].entries()) {
            this.tone(t + offset, 127 * p, beat === 3 ? .28 : .14, .13, 53 * p);
            this.timber(t + offset, 191 * p, .039);
          }
          break;
        case '30':
          this.modes(t, 718 * p, .074, BELL);
          this.modes(t + .22, 718 * p, .083, BELL);
          break;
        default:
          this.timber(t, 388 * p, .055);
          this.pluck(t + .017, 587 * p, .048, .23);
      }
    }, 0);
  }

  playWorkTick(kind: Work): void {
    this.cue(`work-${kind}`, 0.44, (t, p) => {
      switch (kind) {
        case 'wood':
          this.timber(t, 164 * p, 0.095);
          this.friction(t + 0.013, 0.069, 3400, 1260, 0.095);
          this.friction(t + 0.049, 0.033, 4300, 2170, 0.041);
          break;
        case 'mine':
          this.modes(t, 1090 * p, 0.051, STEEL);
          this.tone(t, 121 * p, 0.077, 0.064);
          this.friction(t + 0.038, 0.115, 1770, 530, 0.087);
          this.friction(t + 0.106, 0.041, 2940, 1620, 0.045);
          break;
        case 'build':
          this.impact(t, 185 * p, 82 * p, .058, .051);
          this.timber(t, 133 * p, 0.105);
          this.tone(t, 882 * p, 0.094, 0.033);
          this.timber(t + 0.125, 183 * p, 0.064);
          break;
        case 'food':
          this.friction(t, 0.17, 1360, 3300, 0.13, 'bandpass', 0.046);
          this.friction(t + 0.093, 0.139, 2850, 870, 0.096, 'bandpass', 0.039);
          break;
      }
    });
  }

  playCombatHit(kind: Hit, pan?: number, gain?: number): void {
    this.cue(`hit-${kind}`, kind === 'siege' ? 0.30 : 0.11, (t, p) => {
      switch (kind) {
        case 'sword':
          this.impact(t, 419 * p, 168 * p, .044, .06);
          this.friction(t, 0.086, 4650, 1930, 0.18);
          this.modes(t + 0.011, 808 * p, 0.064, STEEL);
          this.tone(t + 0.02, 605 * p, 0.136, 0.045, 584 * p);
          break;
        case 'arrow':
          this.pluck(t, 342 * p, 0.043);
          this.friction(t + 0.012, 0.093, 3650, 1270, 0.13, 'bandpass', 0.013);
          this.tone(t + 0.096, 151 * p, 0.116, 0.094, 73 * p);
          this.friction(t + 0.097, 0.075, 1250, 410, 0.21, 'lowpass');
          break;
        case 'siege':
          this.impact(t, 127 * p, 43 * p, .52, .17);
          this.friction(t, 0.65, 780, 90, 0.5, 'lowpass');
          this.timber(t + 0.08, 110 * p, 0.073);
          this.friction(t + 0.18, 0.34, 1820, 430, 0.14);
          break;
      }
    }, pan, gain);
  }

  playCannonBlast(pan?: number, gain?: number): void {
    this.cue('cannon-blast', 0.32, (t, p) => {
      this.friction(t, 0.085, 5100, 1300, 0.27);
      this.tone(t, 102 * p, 0.72, 0.28, 37 * p);
      this.friction(t + 0.012, 0.83, 2100, 95, 0.52, 'lowpass', 0.009);
      this.tone(t + 0.085, 62 * p, 0.48, 0.085, 42 * p);
    }, pan, gain);
  }

  playPetardBlast(): void {
    this.cue('petard', 0.20, (t, pitch) => {
      this.friction(t, 0.085, 3600, 580, 0.42, 'lowpass');
      this.tone(t, 122 * pitch, 0.50, 0.31, 45 * pitch);
      this.friction(t + 0.02, 1.10, 1400, 70, 0.64, 'lowpass', 0.008);
      this.tone(t + 0.06, 68 * pitch, 0.91, 0.18, 38 * pitch);
      this.timber(t + 0.19, 172 * pitch, 0.072);
      this.timber(t + 0.32, 121 * pitch, 0.042);
    });
  }

  playGunpowder(kind: GunpowderSound): void {
    if (kind === 'matchlock') return this.playMatchlock();
    if (kind === 'petard') return this.playPetardBlast();
    this.cue(kind, kind === 'greek_fire' ? .24 : .30, (t, pitch) => {
      if (kind === 'greek_fire') {
        this.friction(t,.30,370,1590,.32,'bandpass',.037);
        this.friction(t+.08,.37,4300,1850,.17,'highpass',.022);
        return;
      }
      if (kind === 'raft_blast') {
        this.tone(t,124*pitch,.80,.28,35*pitch);
        this.friction(t,.94,2660,110,.50,'lowpass');
        this.timber(t+.046,156*pitch,.10);
        this.timber(t+.128,106*pitch,.082);
      }
      const splash = t + (kind === 'raft_blast' ? .15 : 0);
      this.tone(splash,155*pitch,.19,.13,59*pitch);
      this.friction(splash,.36,850,2670,.30,'bandpass',.011);
      this.friction(splash+.14,.61,3710,730,.20,'bandpass',.075);
    });
  }

  playMatchlock(): void {
    this.cue('matchlock', 0.055, (t, pitch) => {
      this.friction(t, 0.055, 6800, 2100, 0.55, 'highpass', 0.001);
      this.impact(t + .002, 360 * pitch, 102 * pitch, .092, .15);
      this.friction(t + 0.009, 0.18, 3100, 380, 0.36, 'lowpass');
    });
  }

  playRoyalEdictHorn(): void {
    this.cue('royal-edict', 1.3, (t, p) => {
      const root = 196 * p;
      this.horn(t, root, 1.2, 0.17);
      this.horn(t + 0.11, root * 1.5, 1.05, 0.14);
    });
  }

  playIceTransition(frozen: boolean): void {
    if (frozen) {
      this.cue('ice-crack', .5, (t, p) => {
        this.friction(t, .032, 5600, 1700, .21, 'highpass');
        this.tone(t + .009, 1950 * p, .24, .071, 540 * p);
        this.friction(t + .073, .053, 3800, 1260, .14);
        this.tone(t + .077, 980 * p, .25, .048, 270 * p);
      });
    } else {
      this.cue('ice-thaw', .5, (t, p) => {
        this.friction(t, .54, 2300, 780, .12, 'bandpass', .075);
        this.tone(t + .063, 690 * p, .086, .047, 1140 * p);
        this.tone(t + .235, 520 * p, .11, .042, 920 * p);
        this.tone(t + .371, 610 * p, .104, .033, 1020 * p);
      });
    }
  }

  playTreatyTick(): void {
    this.cue('treaty-tick', .07, (t, p) => {
      this.tone(t, 1370 * p, .046, .066);
      this.tone(t, 2380 * p, .018, .029);
    }, 0);
  }

  playTreatyHorn(): void {
    this.cue('treaty-horn', 1.5, (t, p) => {
      this.horn(t, 110 * p, .36, .17);
      this.horn(t + .28, 146.83 * p, .34, .17);
      this.horn(t + .56, 164.81 * p, 1.07, .19);
      this.horn(t + .61, 82.405 * p, .96, .10);
    }, 0);
  }

  playTurretComplete(id: TurretUpgradeId): void {
    if (id === 'cannon') {
      this.cue('turret-cannon', .45, (t, p) => {
        this.timber(t, 130 * p, .080);
        this.tone(t + .107, 90 * p, .68, .22, 39 * p);
        this.friction(t + .112, .61, 1680, 100, .38, 'lowpass');
      });
    } else if (id === 'boiling_oil') {
      this.cue('turret-oil', .45, (t, p) => {
        this.friction(t, .65, 1250, 4200, .24, 'bandpass', .08);
        for (let i = 0; i < 4; i++) {
          this.tone(t + .07 + .094 * i, (252 + 33 * i) * p, .06, .054, (410 + 47 * i) * p);
        }
      });
    } else {
      this.cue('turret-springald', .45, (t, p) => {
        for (let i = 0; i < 4; i++) {
          this.timber(t + i * .061, (180 + 25 * i) * p, .061);
        }
        this.pluck(t + .266, 430 * p, .10, .41);
      });
    }
  }

  playAmbushStrike(): void {
    this.playTacticalCallout('ambush');
  }

  playTacticalCallout(kind: TacticalCallout, pan?: number, gain?: number): void {
    this.cue('tactic-' + kind, kind === 'ambush' ? .25 : .72, (t, p) => {
      switch (kind) {
        case 'charge':
          this.horn(t, 247 * p, .20, .106);
          this.horn(t + .16, 370 * p, .36, .11);
          for (const beat of [.02, .12, .18, .36]) this.impact(t + beat, 111 * p, 52 * p, .12, .086);
          break;
        case 'brace':
          this.timber(t, 163 * p, .11);
          this.timber(t + .026, 139 * p, .083);
          this.modes(t + .04, 1140 * p, .052, STEEL);
          break;
        case 'stakes':
          this.timber(t, 230 * p, .105);
          this.friction(t + .014, .08, 4350, 910, .18);
          this.tone(t + .06, 140 * p, .19, .09, 338 * p);
          this.friction(t + .12, .29, 1550, 570, .107, 'bandpass', .045);
          break;
        case 'wall_breach':
          this.friction(t, .66, 1220, 150, .29, 'lowpass');
          this.fallingMasonry(t, p);
          break;
        case 'ambush':
          this.friction(t, .103, 1300, 6250, .24, 'bandpass', .032);
          this.modes(t + .072, 740 * p, .086, STEEL);
          this.tone(t + .073, 210 * p, .145, .127, 74 * p);
      }
    }, pan, gain);
  }

  playAbility(abilityId: string): void {
    this.cue('ability', .24, (t, p) => {
      if (abilityId.includes('shield')) {
        for (const beat of [0, .046]) {
          this.impact(t + beat, 186 * p, 81 * p, .14, .10);
          this.modes(t + beat, 478 * p, .050, STEEL);
        }
      } else if (abilityId.includes('march')) {
        for (const beat of [0, .095, .19]) {
          this.impact(t + beat, 145 * p, 61 * p, .15, .11);
          this.friction(t + beat, .055, 1300, 370, .062);
        }
      } else if (abilityId.includes('volley') || abilityId.includes('salvo')) {
        this.tone(t, 1640 * p, .14, .059, 2160 * p);
        for (const [i, hz] of [426, 492, 458].entries()) this.pluck(t + .14 + i * .021, hz * p, .06, .15);
      } else {
        this.horn(t, 293.66 * p, .22, .097);
      }
    });
  }

  playFormationDeploy(): void {
    this.cue('formation', .31, (t, p) => {
      for (const beat of [0, .145]) {
        this.impact(t + beat, 144 * p, 67 * p, .12, .10);
        this.friction(t + beat, .077, 1120, 280, .084, 'lowpass');
      }
      this.modes(t + .19, 940 * p, .038, STEEL);
    });
  }

  playWallMount(mounted: boolean): void {
    this.cue('wall-mount', .36, (t, p) => {
      const steps = mounted ? [167, 209, 252] : [225, 178, 113];
      for (const [i, hz] of steps.entries()) this.timber(t + i * .083, hz * p, .071);
      this.friction(t + .20, .074, 2780, 1400, .077);
      this.tone(t + .219, 1190 * p, .04, .033);
    });
  }

  playTreeFall(pan?: number, gain?: number): void {
    this.cue('tree-fall', .51, (t, p) => {
      this.friction(t, .24, 490, 1970, .17, 'bandpass', .06);
      this.timber(t + .16, 172 * p, .11);
      this.timber(t + .193, 228 * p, .077);
      this.friction(t + .22, .49, 3530, 390, .22, 'lowpass', .078);
      this.impact(t + .36, 105 * p, 42 * p, .29, .12);
    }, pan, gain);
  }

  private fallingMasonry(t: number, p: number): void {
    this.impact(t, 132 * p, 37 * p, .52, .18);
    for (const [i, beat] of [.14, .31, .42, .52].entries()) {
      this.impact(t + beat, (198 + 35 * i) * p, 68 * p, .16, .09 - .015 * i);
      this.friction(t + beat, .10, 1560, 360, .085 - .012 * i);
    }
  }

  playBuildingCollapse(pan?: number, gain?: number): void {
    this.cue('building-collapse', .83, (t, p) => {
      this.timber(t, 166 * p, .12);
      this.timber(t + .072, 112 * p, .095);
      this.friction(t + .06, 1.04, 1720, 95, .31, 'lowpass', .10);
      this.fallingMasonry(t + .19, p);
    }, pan, gain);
  }

  playConstructionCancel(pan: number, gain: number): void {
    this.cue('construction-cancel', .28, (t, p) => {
      this.friction(t, .13, 1780, 650, .092);
      this.timber(t + .055, 203 * p, .066);
      this.tone(t + .14, 374 * p, .07, .038, 246 * p);
    }, pan, gain);
  }

  playBridgeStep(stone: boolean, pan: number, gain: number): void {
    this.cue('bridge-step', .22, (t, p) => {
      if (stone) {
        this.tone(t, 247 * p, .06, .054, 127 * p);
        this.friction(t, .065, 2230, 690, .084);
      } else {
        this.timber(t, 142 * p, .069);
        this.tone(t + .035, 257 * p, .12, .028, 189 * p);
      }
    }, pan, gain);
  }

  playMonkChant(pan?: number, gain?: number): void {
    this.cue('monk-chant', 1.8, (t, p) => {
      this.chantVoice(t, 146.83 * p, 1.48, .095);
      this.chantVoice(t + .092, 146.83 * 1.5 * p, 1.35, .074);
    }, pan, gain);
  }

  playRelicChime(): void {
    this.cue('relic-chime', 1.05, (t, p) => {
      for (const [i, hz] of [261.63, 329.63, 392].entries()) this.modes(t + i * .165, hz * p, .064, BELL);
    });
  }

  playTownBell(): void {
    this.cue('town-bell', 0.79, (t, p) => {
      this.modes(t, 185 * p, 0.15, BELL);
      this.friction(t, 0.062, 2300, 530, 0.12);
    });
  }

  playGateLock(locked: boolean, pan?: number, gain?: number): void {
    this.cue(locked ? 'lock' : 'unlock', .20, (t, p) => {
      this.friction(t, .069, locked ? 2350 : 760, locked ? 540 : 2840, .104);
      this.modes(t + .067, (locked ? 419 : 792) * p, .061, STEEL);
    }, pan, gain);
  }

  playGateToggle(open = true, pan?: number, gain?: number): void {
    this.cue(open ? 'gate-open' : 'gate-close', 0.36, (t, p) => {
      this.friction(t, 0.54, open ? 280 : 740, open ? 740 : 280, 0.26, 'lowpass', 0.075);
      for (let i = 0; i < 4; i++) {
        this.tone(t + 0.061 * i, (210 + i * 21) * p, 0.102, 0.044, (171 + i * 13) * p);
      }
      this.timber(t + 0.44, (open ? 143 : 98) * p, open ? .068 : .12);
      this.modes(t + 0.459, 390 * p, open ? .042 : .085, STEEL);
    }, pan, gain);
  }

  playTributeCoins(): void {
    this.cue('coins', 0.33, (t, p) => {
      const count = 3 + Math.floor(Math.random() * 3);
      for (let i = 0; i < count; i++) {
        const strike = t + i * 0.06 + Math.random() * 0.026;
        const hz = (1370 + 95 * (i % 3)) * p;
        this.tone(strike, hz, 0.19, 0.045);
        this.tone(strike, hz * 2.31, 0.082, 0.021);
        this.friction(strike, 0.024, 3770, 2220, 0.07);
      }
    });
  }

  playDiplomacyHorn(stance: 'ally' | 'neutral' | 'enemy'): void {
    this.cue(`diplomacy-${stance}`, 0.97, (t, p) => {
      if (stance === 'ally') {
        this.pluck(t, 293.66 * p, 0.084);
        this.pluck(t + 0.14, 369.99 * p, 0.078);
        this.horn(t + 0.22, 220 * p, 0.85, 0.14);
      } else if (stance === 'neutral') {
        this.modes(t, 247 * p, 0.085, BELL);
      } else {
        this.horn(t, 146.83 * p, 0.48, 0.15);
        this.horn(t + 0.42, 110 * p, 0.99, 0.16);
      }
    });
  }

  playMapFlare(): void {
    this.cue('flare', 0.25, (t, p) => {
      this.friction(t, 0.14, 2970, 1770, 0.068, 'bandpass', 0.015);
      this.tone(t, 950 * p, 0.115, 0.07, 1230 * p);
      this.tone(t + 0.126, 1450 * p, 0.19, 0.067, 1340 * p);
      this.tone(t + 0.127, 2900 * p, 0.097, 0.012);
    });
  }

  playSelectUnit(tags: readonly string[] = []): void {
    this.cue('selection', 0.13, (t, p) => unitFoley(this, t, p, tags, false));
  }

  playSelectBuilding(defId?: string, tags: readonly string[] = []): void {
    this.cue('selection', 0.13, (t, p) => buildingFoley(this, t, p, defId, tags));
  }

  playOrderMove(tags: readonly string[] = []): void {
    this.cue('move', 0.15, (t, p) => unitFoley(this, t, p, tags, true));
  }

  playOrderGather(): void {
    this.cue('gather', 0.12, (t, p) => {
      this.friction(t, 0.075, 2460, 1050, 0.094);
      this.pluck(t + 0.03, 296 * p, 0.066);
    });
  }

  playOrderAttack(): void {
    this.cue('attack', 0.16, (t, p) => {
      this.timber(t, 141 * p, 0.09);
      this.modes(t + 0.035, 595 * p, 0.047, STEEL);
    });
  }

  playBuildPlace(): void {
    this.cue('place', 0.18, (t, p) => {
      this.timber(t, 115 * p, 0.10);
      this.friction(t + 0.026, 0.13, 1080, 360, 0.15, 'lowpass');
    });
  }

  playBuildComplete(): void {
    this.cue('complete', 0.34, (t, p) => {
      this.timber(t, 218 * p, 0.076);
      this.pluck(t + 0.08, 330 * p, 0.078);
      this.modes(t + 0.17, 440 * p, 0.055, STEEL);
    });
  }

  playTrainComplete(): void {
    this.cue('trained', 0.33, (t, p) => {
      this.pluck(t, 294 * p, 0.065);
      this.horn(t + 0.079, 220 * p, 0.36, 0.093);
    });
  }

  playPolicySwitch(): void {
    this.cue('policy', .54, (t, p) => {
      this.friction(t, .173, 1300, 3020, .146, 'bandpass', .032);
      this.friction(t + .09, .105, 2210, 735, .091, 'bandpass', .018);
      this.timber(t + .178, 108 * p, .121);
      this.tone(t + .18, 471 * p, .207, .044);
      this.tone(t + .181, 782 * p, .137, .024);
    });
  }

  playDoctrineAdopt(): void {
    this.cue('doctrine', 1.4, (t, p) => {
      // A low G, an open fifth and a major tenth bloom in succession.
      this.modes(t, 196 * p, .101, CHARTER_BELL);
      this.modes(t + .139, 294 * p, .072, CHARTER_BELL);
      this.modes(t + .273, 490 * p, .062, CHARTER_BELL);
    });
  }

  playWaystationCapture(): void {
    this.cue('waystation', .91, (t, p) => {
      this.horn(t, 247 * p, .319, .102);
      this.horn(t + .202, 370 * p, .484, .103);
      this.modes(t + .354, 735 * p, .045, CHARTER_BELL);
    });
  }

  playVeteranPromote(rank = 1): void {
    const tier = rank >= 3 ? 3 : rank >= 2 ? 2 : 1;
    this.cue(`promote-${tier}`, .84, (t, p) => {
      const notes = PROMOTION_CALLS[tier - 1]!;
      notes.forEach((ratio, index) => {
        const at = t + index * .153;
        this.horn(at, 261.63 * p * ratio, index === notes.length - 1 ? .46 : .202, .103);
      });
      if (tier === 3) {
        this.pluck(t + .468, 1046.5 * p, .046);
        this.tone(t + .468, 784 * p, .627, .032);
      }
    });
  }

  playTechComplete(): void {
    this.cue('tech-complete', .67, (t, p) => {
      for (const [index, hz] of [349.23, 440, 523.25, 698.46].entries()) {
        this.pluck(t + index * .092, hz * p, .079 - .007 * index, .49);
      }
    });
  }

  playDepositResource(): void {
    this.cue('deposit', 0.21, (t, p) => {
      this.timber(t, 172 * p, 0.067);
      this.modes(t + 0.049, 718 * p, 0.037, STEEL);
    });
  }

  playError(): void {
    this.cue('error', 0.21, (t, p) => {
      this.timber(t, 220 * p, 0.066);
      this.timber(t + 0.094, 147 * p, 0.068);
    });
  }
}
