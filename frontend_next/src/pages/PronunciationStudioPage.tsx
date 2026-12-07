import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { motion } from 'framer-motion';
import {
  Activity,
  AudioWaveform,
  CheckCircle2,
  Headphones,
  Info,
  Lightbulb,
  Loader2,
  Mic,
  Play,
  RefreshCw,
  Search,
  Square,
  Volume2,
  XCircle,
} from 'lucide-react';
import { useLearnerPreferences } from '../components/Layout';
import { apiGet, apiPost } from '../lib/api';
import { zopaAudio } from '../lib/audio';
import { ZOPA_MOTION_TOKENS, usePrefersReducedMotion } from '../lib/motion';
import { zopaBus } from '../lib/zopaBus';
import type { PreferredAccent } from '../types';

type RawMinimalPair =
  | string
  | [string, string]
  | string[]
  | { word1?: string; word2?: string; a?: string; b?: string; ipa1?: string; ipa2?: string };

interface ParsedMinimalPair {
  word1: string;
  word2: string;
  ipa1?: string;
  ipa2?: string;
}

interface IpaPhoneme {
  id: number;
  symbol: string;
  type?: string;
  category?: string;
  name_vi?: string;
  mouth_diagram_svg?: string;
  tongue_lip_guide_vi?: string;
  spelling_patterns?: string[];
  minimal_pairs?: RawMinimalPair[];
  example_words?: Array<{ word?: string; ipa?: string } | string>;
  youtube_video_id?: string;
}

interface WordBreakdown {
  word?: string;
  ipa_uk?: string;
  ipa_us?: string;
  syllables?: string[];
  phonemes?: string[];
  meaning_vi?: string;
  pos?: string;
  cefr?: string;
}

type Pt = [number, number];
type LipMode = 'spread' | 'neutral' | 'open' | 'rounded' | 'closed' | 'labiodental';
type ContactZone =
  | 'none'
  | 'bilabial'
  | 'labiodental'
  | 'dental'
  | 'alveolar'
  | 'postalveolar'
  | 'palatal'
  | 'velar'
  | 'glottal';

interface TonguePose {
  tip: Pt;
  blade: Pt;
  body: Pt;
  root: Pt;
}

interface PhonemeArticulationSpec {
  key: string;
  manner: string;
  placeVi: string;
  voiced: boolean;
  nasal?: boolean;
  lips: LipMode;
  contact: ContactZone;
  tongue: TonguePose;
  glideEnd?: {
    tongue: TonguePose;
    lips: LipMode;
  };
  cognate?: string;
  sampleSentence: string;
}

const CONTACT_ANCHORS: Record<Exclude<ContactZone, 'none'>, { x: number; y: number; label: string }> = {
  bilabial: { x: 64, y: 122, label: 'Môi – Môi' },
  labiodental: { x: 74, y: 118, label: 'Răng trên – Môi dưới' },
  dental: { x: 85, y: 112, label: 'Đầu lưỡi – Răng cửa' },
  alveolar: { x: 112, y: 95, label: 'Đầu lưỡi – Lợi (Alveolar)' },
  postalveolar: { x: 132, y: 86, label: 'Sau lợi – Ngạc trước' },
  palatal: { x: 168, y: 78, label: 'Ngạc cứng (Palatal)' },
  velar: { x: 214, y: 92, label: 'Ngạc mềm (Velar)' },
  glottal: { x: 244, y: 215, label: 'Thanh môn (Glottis)' },
};

// Anatomical Tongue Presets (Sagittal SVG coordinates inside 360x270 viewBox, facing left)
const TONGUE_POSES = {
  highFront: { tip: [98, 126], blade: [128, 102], body: [172, 92], root: [228, 152] } as TonguePose,
  nearHighFront: { tip: [102, 130], blade: [134, 108], body: [176, 100], root: [228, 156] } as TonguePose,
  midFront: { tip: [104, 140], blade: [138, 118], body: [180, 112], root: [230, 162] } as TonguePose,
  lowFront: { tip: [106, 154], blade: [142, 136], body: [186, 132], root: [232, 168] } as TonguePose,
  centralMid: { tip: [114, 144], blade: [152, 124], body: [194, 118], root: [232, 164] } as TonguePose,
  centralTense: { tip: [116, 136], blade: [154, 114], body: [194, 110], root: [232, 158] } as TonguePose,
  lowCentral: { tip: [116, 154], blade: [154, 138], body: [198, 134], root: [234, 170] } as TonguePose,
  highBack: { tip: [132, 146], blade: [168, 118], body: [212, 96], root: [238, 150] } as TonguePose,
  nearHighBack: { tip: [130, 148], blade: [166, 124], body: [208, 104], root: [236, 156] } as TonguePose,
  midBack: { tip: [130, 154], blade: [168, 132], body: [212, 114], root: [238, 162] } as TonguePose,
  lowBack: { tip: [132, 162], blade: [172, 146], body: [216, 134], root: [240, 172] } as TonguePose,
  bilabial: { tip: [106, 144], blade: [146, 126], body: [192, 122], root: [234, 164] } as TonguePose,
  labiodental: { tip: [104, 142], blade: [144, 126], body: [190, 122], root: [234, 164] } as TonguePose,
  dental: { tip: [85, 114], blade: [124, 112], body: [176, 116], root: [230, 162] } as TonguePose,
  alveolarStop: { tip: [110, 96], blade: [138, 104], body: [184, 114], root: [232, 160] } as TonguePose,
  alveolarFric: { tip: [112, 102], blade: [136, 104], body: [182, 112], root: [232, 160] } as TonguePose,
  postalveolar: { tip: [124, 96], blade: [142, 92], body: [184, 102], root: [232, 156] } as TonguePose,
  palatal: { tip: [120, 134], blade: [146, 98], body: [176, 82], root: [230, 150] } as TonguePose,
  velar: { tip: [128, 146], blade: [164, 124], body: [212, 92], root: [238, 150] } as TonguePose,
  glottal: { tip: [116, 146], blade: [152, 128], body: [194, 124], root: [234, 164] } as TonguePose,
  alveolarApprox: { tip: [128, 108], blade: [154, 110], body: [196, 114], root: [234, 160] } as TonguePose,
};

const ARTICULATION_SPECS: Record<string, PhonemeArticulationSpec> = {
  // 12 Monophthongs
  'iː': { key: 'iː', manner: 'Nguyên âm dài · Cao trước', placeVi: 'Lưỡi nâng cao phía trước, môi dẹt rộng', voiced: true, lips: 'spread', contact: 'none', tongue: TONGUE_POSES.highFront, sampleSentence: 'We need to see the green sea this week.' },
  'ɪ': { key: 'ɪ', manner: 'Nguyên âm ngắn · Gần cao trước', placeVi: 'Lưỡi thả lỏng hơn /iː/, môi hơi mở tự nhiên', voiced: true, lips: 'neutral', contact: 'none', tongue: TONGUE_POSES.nearHighFront, sampleSentence: 'Tim will sit with his little sister.' },
  'ʊ': { key: 'ʊ', manner: 'Nguyên âm ngắn · Gần cao sau', placeVi: 'Thân lưỡi nâng nhẹ về sau, môi tròn vừa', voiced: true, lips: 'rounded', contact: 'none', tongue: TONGUE_POSES.nearHighBack, sampleSentence: 'Look at the good cook reading a book.' },
  'uː': { key: 'uː', manner: 'Nguyên âm dài · Cao sau', placeVi: 'Thân lưỡi nâng cao về sau, môi chu tròn chặt', voiced: true, lips: 'rounded', contact: 'none', tongue: TONGUE_POSES.highBack, sampleSentence: 'The blue moon shone above the cool pool.' },
  'e': { key: 'e', manner: 'Nguyên âm ngắn · Giữa trước', placeVi: 'Đầu lưỡi thấp sau răng dưới, thân trước nâng vừa', voiced: true, lips: 'neutral', contact: 'none', tongue: TONGUE_POSES.midFront, sampleSentence: 'Ben met ten friends at the red desk.' },
  'ə': { key: 'ə', manner: 'Nguyên âm trung tâm (Schwa)', placeVi: 'Lưỡi và môi hoàn toàn thả lỏng ở vị trí giữa', voiced: true, lips: 'neutral', contact: 'none', tongue: TONGUE_POSES.centralMid, sampleSentence: 'About a banana, another camera arrived.' },
  'ɜː': { key: 'ɜː', manner: 'Nguyên âm dài · Giữa trung tâm', placeVi: 'Giữa lưỡi nâng nhẹ, môi giữ thư giãn', voiced: true, lips: 'neutral', contact: 'none', tongue: TONGUE_POSES.centralTense, sampleSentence: 'Her first bird learned to turn early.' },
  'ɔː': { key: 'ɔː', manner: 'Nguyên âm dài · Giữa sau', placeVi: 'Cuống lưỡi kéo về sau, môi tròn mở dọc', voiced: true, lips: 'rounded', contact: 'none', tongue: TONGUE_POSES.midBack, sampleSentence: 'Paul saw four tall horses walking outdoors.' },
  'æ': { key: 'æ', manner: 'Nguyên âm ngắn · Thấp trước', placeVi: 'Hàm hạ rộng, thân trước lưỡi ép thấp', voiced: true, lips: 'open', contact: 'none', tongue: TONGUE_POSES.lowFront, sampleSentence: 'The black cat sat on a flat mat.' },
  'ʌ': { key: 'ʌ', manner: 'Nguyên âm ngắn · Thấp trung tâm', placeVi: 'Lưỡi hạ nhẹ ở giữa khoang miệng, thả lỏng', voiced: true, lips: 'open', contact: 'none', tongue: TONGUE_POSES.lowCentral, sampleSentence: 'My cousin loves running under the summer sun.' },
  'ɑː': { key: 'ɑː', manner: 'Nguyên âm dài · Thấp sau', placeVi: 'Hàm mở rộng, lưỡi hạ thấp về phía sau', voiced: true, lips: 'open', contact: 'none', tongue: TONGUE_POSES.lowBack, sampleSentence: 'Mark parked his large car near the farm.' },
  'ɒ': { key: 'ɒ', manner: 'Nguyên âm ngắn · Thấp sau tròn nhẹ', placeVi: 'Lưỡi hạ thấp sau, môi hơi tròn mở', voiced: true, lips: 'rounded', contact: 'none', tongue: TONGUE_POSES.lowBack, sampleSentence: 'Tom got a hot pot from the shop.' },

  // 8 Diphthongs (with Glide start -> end poses)
  'ɪə': { key: 'ɪə', manner: 'Nguyên âm đôi · Hướng tâm', placeVi: 'Trượt từ /ɪ/ cao trước về /ə/ trung tâm', voiced: true, lips: 'neutral', contact: 'none', tongue: TONGUE_POSES.nearHighFront, glideEnd: { tongue: TONGUE_POSES.centralMid, lips: 'neutral' }, sampleSentence: 'Come here and hear the clear idea.' },
  'eɪ': { key: 'eɪ', manner: 'Nguyên âm đôi · Nâng trước', placeVi: 'Trượt từ /e/ lên /ɪ/, môi hơi dẹt dần', voiced: true, lips: 'neutral', contact: 'none', tongue: TONGUE_POSES.midFront, glideEnd: { tongue: TONGUE_POSES.nearHighFront, lips: 'spread' }, sampleSentence: 'They may stay late on the rainy day.' },
  'ʊə': { key: 'ʊə', manner: 'Nguyên âm đôi · Hướng tâm', placeVi: 'Trượt từ /ʊ/ môi tròn về /ə/ thả lỏng', voiced: true, lips: 'rounded', contact: 'none', tongue: TONGUE_POSES.nearHighBack, glideEnd: { tongue: TONGUE_POSES.centralMid, lips: 'neutral' }, sampleSentence: 'Sure, the pure tour is for tourists.' },
  'ɔɪ': { key: 'ɔɪ', manner: 'Nguyên âm đôi · Nâng trước', placeVi: 'Trượt từ /ɔː/ môi tròn sang /ɪ/ môi dẹt', voiced: true, lips: 'rounded', contact: 'none', tongue: TONGUE_POSES.midBack, glideEnd: { tongue: TONGUE_POSES.nearHighFront, lips: 'spread' }, sampleSentence: 'The boy enjoyed the noisy toy voice.' },
  'əʊ': { key: 'əʊ', manner: 'Nguyên âm đôi · Nâng sau', placeVi: 'Trượt từ /ə/ thả lỏng sang /ʊ/ chu môi tròn', voiced: true, lips: 'neutral', contact: 'none', tongue: TONGUE_POSES.centralMid, glideEnd: { tongue: TONGUE_POSES.nearHighBack, lips: 'rounded' }, sampleSentence: 'Go home slowly along the snowy road.' },
  'eə': { key: 'eə', manner: 'Nguyên âm đôi · Hướng tâm', placeVi: 'Trượt từ /e/ mở về /ə/ thư giãn', voiced: true, lips: 'open', contact: 'none', tongue: TONGUE_POSES.midFront, glideEnd: { tongue: TONGUE_POSES.centralMid, lips: 'neutral' }, sampleSentence: 'Where did Claire share the spare chair?' },
  'aɪ': { key: 'aɪ', manner: 'Nguyên âm đôi · Nâng trước', placeVi: 'Mở hàm ở /a/ rồi nâng lưỡi lên /ɪ/', voiced: true, lips: 'open', contact: 'none', tongue: TONGUE_POSES.lowCentral, glideEnd: { tongue: TONGUE_POSES.nearHighFront, lips: 'spread' }, sampleSentence: 'I like riding my bike at night.' },
  'aʊ': { key: 'aʊ', manner: 'Nguyên âm đôi · Nâng sau', placeVi: 'Mở hàm ở /a/ rồi khép môi tròn về /ʊ/', voiced: true, lips: 'open', contact: 'none', tongue: TONGUE_POSES.lowCentral, glideEnd: { tongue: TONGUE_POSES.nearHighBack, lips: 'rounded' }, sampleSentence: 'How loud is the brown house downtown?' },

  // 24 Consonants
  'p': { key: 'p', manner: 'Âm tắc (Plosive) · Vô thanh', placeVi: 'Khép chặt hai môi bật hơi mạnh, không rung dây thanh', voiced: false, lips: 'closed', contact: 'bilabial', tongue: TONGUE_POSES.bilabial, cognate: '/b/', sampleSentence: 'Peter packed a pair of purple pens.' },
  'b': { key: 'b', manner: 'Âm tắc (Plosive) · Hữu thanh', placeVi: 'Khép hai môi bật ra kèm rung dây thanh', voiced: true, lips: 'closed', contact: 'bilabial', tongue: TONGUE_POSES.bilabial, cognate: '/p/', sampleSentence: 'Bob bought a big blue bag by the bay.' },
  't': { key: 't', manner: 'Âm tắc (Plosive) · Vô thanh', placeVi: 'Đầu lưỡi chạm lợi trên bật hơi, không rung thanh quản', voiced: false, lips: 'neutral', contact: 'alveolar', tongue: TONGUE_POSES.alveolarStop, cognate: '/d/', sampleSentence: 'Take two tickets to the train station.' },
  'd': { key: 'd', manner: 'Âm tắc (Plosive) · Hữu thanh', placeVi: 'Đầu lưỡi chạm lợi trên bật ra kèm rung thanh quản', voiced: true, lips: 'neutral', contact: 'alveolar', tongue: TONGUE_POSES.alveolarStop, cognate: '/t/', sampleSentence: 'David drove down the road every day.' },
  'tʃ': { key: 'tʃ', manner: 'Âm tắc–xát (Affricate) · Vô thanh', placeVi: 'Mặt lưỡi áp sau lợi rồi xát hơi mạnh, môi hơi chu', voiced: false, lips: 'rounded', contact: 'postalveolar', tongue: TONGUE_POSES.postalveolar, cognate: '/dʒ/', sampleSentence: 'Check the cheap cheese sandwich for lunch.' },
  'dʒ': { key: 'dʒ', manner: 'Âm tắc–xát (Affricate) · Hữu thanh', placeVi: 'Mặt lưỡi áp sau lợi rồi xát nhẹ kèm rung dây thanh', voiced: true, lips: 'rounded', contact: 'postalveolar', tongue: TONGUE_POSES.postalveolar, cognate: '/tʃ/', sampleSentence: 'Jack just joined a gentle jazz group.' },
  'k': { key: 'k', manner: 'Âm tắc (Plosive) · Vô thanh', placeVi: 'Cuống lưỡi nâng chạm ngạc mềm bật hơi, không rung', voiced: false, lips: 'neutral', contact: 'velar', tongue: TONGUE_POSES.velar, cognate: '/g/', sampleSentence: 'Kate kept the key in the kitchen.' },
  'g': { key: 'g', manner: 'Âm tắc (Plosive) · Hữu thanh', placeVi: 'Cuống lưỡi chạm ngạc mềm bật ra kèm rung thanh quản', voiced: true, lips: 'neutral', contact: 'velar', tongue: TONGUE_POSES.velar, cognate: '/k/', sampleSentence: 'Grace grew green grapes in the garden.' },
  'f': { key: 'f', manner: 'Âm xát (Fricative) · Vô thanh', placeVi: 'Răng trên chạm nhẹ môi dưới đẩy luồng hơi, không rung', voiced: false, lips: 'labiodental', contact: 'labiodental', tongue: TONGUE_POSES.labiodental, cognate: '/v/', sampleSentence: 'Five fresh fish fried on Friday.' },
  'v': { key: 'v', manner: 'Âm xát (Fricative) · Hữu thanh', placeVi: 'Răng trên chạm môi dưới, xát hơi kèm rung dây thanh', voiced: true, lips: 'labiodental', contact: 'labiodental', tongue: TONGUE_POSES.labiodental, cognate: '/f/', sampleSentence: 'Victor visited seven villages in the valley.' },
  'θ': { key: 'θ', manner: 'Âm xát (Fricative) · Vô thanh', placeVi: 'Đầu lưỡi đặt nhẹ giữa hai hàm răng đẩy hơi, không rung', voiced: false, lips: 'neutral', contact: 'dental', tongue: TONGUE_POSES.dental, cognate: '/ð/', sampleSentence: 'Think about three thousand healthy things.' },
  'ð': { key: 'ð', manner: 'Âm xát (Fricative) · Hữu thanh', placeVi: 'Đầu lưỡi chạm nhẹ răng cửa, đẩy hơi kèm rung dây thanh', voiced: true, lips: 'neutral', contact: 'dental', tongue: TONGUE_POSES.dental, cognate: '/θ/', sampleSentence: 'This brother and that mother gathered together.' },
  's': { key: 's', manner: 'Âm xát (Fricative) · Vô thanh', placeVi: 'Đầu lưỡi gần lợi tạo khe hẹp đẩy hơi rít, không rung', voiced: false, lips: 'spread', contact: 'alveolar', tongue: TONGUE_POSES.alveolarFric, cognate: '/z/', sampleSentence: 'Sam sells six small silver spoons.' },
  'z': { key: 'z', manner: 'Âm xát (Fricative) · Hữu thanh', placeVi: 'Đầu lưỡi gần lợi tạo khe hẹp kèm rung mạnh dây thanh', voiced: true, lips: 'spread', contact: 'alveolar', tongue: TONGUE_POSES.alveolarFric, cognate: '/s/', sampleSentence: 'Zoe saw zebras buzzing around the zoo.' },
  'ʃ': { key: 'ʃ', manner: 'Âm xát (Fricative) · Vô thanh', placeVi: 'Thân lưỡi nâng gần sau lợi, môi chu tròn nhẹ', voiced: false, lips: 'rounded', contact: 'postalveolar', tongue: TONGUE_POSES.postalveolar, cognate: '/ʒ/', sampleSentence: 'She washed fresh shoes in the shop.' },
  'ʒ': { key: 'ʒ', manner: 'Âm xát (Fricative) · Hữu thanh', placeVi: 'Vị trí như /ʃ/ nhưng dây thanh rung rõ', voiced: true, lips: 'rounded', contact: 'postalveolar', tongue: TONGUE_POSES.postalveolar, cognate: '/ʃ/', sampleSentence: 'Measure the unusual treasure with pleasure.' },
  'm': { key: 'm', manner: 'Âm mũi (Nasal) · Hữu thanh', placeVi: 'Hai môi khép kín, ngạc mềm hạ cho hơi thoát qua mũi', voiced: true, nasal: true, lips: 'closed', contact: 'bilabial', tongue: TONGUE_POSES.bilabial, sampleSentence: 'Mom made warm lemon muffins this morning.' },
  'n': { key: 'n', manner: 'Âm mũi (Nasal) · Hữu thanh', placeVi: 'Đầu lưỡi chặn lợi, ngạc mềm hạ cho hơi thoát qua mũi', voiced: true, nasal: true, lips: 'neutral', contact: 'alveolar', tongue: TONGUE_POSES.alveolarStop, sampleSentence: 'Nine new notebooks are on the wooden bench.' },
  'ŋ': { key: 'ŋ', manner: 'Âm mũi (Nasal) · Hữu thanh', placeVi: 'Cuống lưỡi chạm ngạc mềm hạ, hơi thoát hoàn toàn qua mũi', voiced: true, nasal: true, lips: 'open', contact: 'velar', tongue: TONGUE_POSES.velar, sampleSentence: 'Singing songs brings strong morning energy.' },
  'h': { key: 'h', manner: 'Âm xát thanh môn · Vô thanh', placeVi: 'Luồng hơi đi thẳng qua thanh môn mở nhẹ, không rung', voiced: false, lips: 'open', contact: 'glottal', tongue: TONGUE_POSES.glottal, sampleSentence: 'Harry helped his happy horse ahead.' },
  'l': { key: 'l', manner: 'Âm biên (Lateral) · Hữu thanh', placeVi: 'Đầu lưỡi chạm lợi, hơi thoát qua hai bên mép lưỡi', voiced: true, lips: 'neutral', contact: 'alveolar', tongue: TONGUE_POSES.alveolarStop, sampleSentence: 'Lily loves yellow lilies by the lake.' },
  'r': { key: 'r', manner: 'Âm tiếp cận sau lợi · Hữu thanh', placeVi: 'Đầu lưỡi uốn nhẹ về sau không chạm vòm miệng, môi hơi tròn', voiced: true, lips: 'rounded', contact: 'postalveolar', tongue: TONGUE_POSES.alveolarApprox, sampleSentence: 'Read the red story right around the river.' },
  'w': { key: 'w', manner: 'Bán nguyên âm môi–ngạc mềm', placeVi: 'Môi chu tròn nhỏ, cuống lưỡi nâng về ngạc mềm', voiced: true, lips: 'rounded', contact: 'bilabial', tongue: TONGUE_POSES.highBack, glideEnd: { tongue: TONGUE_POSES.centralMid, lips: 'neutral' }, sampleSentence: 'We walked west in warm windy weather.' },
  'j': { key: 'j', manner: 'Bán nguyên âm ngạc cứng', placeVi: 'Thân lưỡi nâng sát ngạc cứng rồi trượt mở xuống nguyên âm', voiced: true, lips: 'spread', contact: 'palatal', tongue: TONGUE_POSES.palatal, glideEnd: { tongue: TONGUE_POSES.centralMid, lips: 'neutral' }, sampleSentence: 'Yes, the young student used yellow yarn.' },
};

function normalizePhonemeKey(symbol: string): string {
  const clean = String(symbol || '')
    .replace(/^\/+|\/+$/g, '')
    .trim();
  if (ARTICULATION_SPECS[clean]) return clean;
  const aliases: Record<string, string> = {
    'ː': '',
    'ɡ': 'g',
    'eəʳ': 'eə',
    'ɪəʳ': 'ɪə',
    'ʊəʳ': 'ʊə',
    'oʊ': 'əʊ',
    'ɛ': 'e',
    'ɝ': 'ɜː',
  };
  const mapped = aliases[clean] || clean.replace('ɡ', 'g');
  return ARTICULATION_SPECS[mapped] ? mapped : 'ə';
}

function lerp(a: number, b: number, t: number): number {
  return a + (b - a) * t;
}

function interpolatePose(a: TonguePose, b: TonguePose, t: number): TonguePose {
  return {
    tip: [lerp(a.tip[0], b.tip[0], t), lerp(a.tip[1], b.tip[1], t)],
    blade: [lerp(a.blade[0], b.blade[0], t), lerp(a.blade[1], b.blade[1], t)],
    body: [lerp(a.body[0], b.body[0], t), lerp(a.body[1], b.body[1], t)],
    root: [lerp(a.root[0], b.root[0], t), lerp(a.root[1], b.root[1], t)],
  };
}

interface SagittalDiagramProps {
  phoneme: IpaPhoneme;
  spec: PhonemeArticulationSpec;
  voicedOverride: boolean;
  onToggleVoiced: () => void;
  isAnimating: boolean;
  glideProgress: number;
  onPlayArticulation: () => void;
  onSelectCognate?: (symbol: string) => void;
  reducedMotion: boolean;
}

const SagittalVocalTractSvg: React.FC<SagittalDiagramProps> = ({
  phoneme,
  spec,
  voicedOverride,
  onToggleVoiced,
  isAnimating,
  glideProgress,
  onPlayArticulation,
  onSelectCognate,
  reducedMotion,
}) => {
  const activePose = useMemo(() => {
    if (spec.glideEnd && glideProgress > 0) {
      return interpolatePose(spec.tongue, spec.glideEnd.tongue, glideProgress);
    }
    return spec.tongue;
  }, [spec, glideProgress]);

  const activeLips = spec.glideEnd && glideProgress > 0.55 ? spec.glideEnd.lips : spec.lips;

  // Lip aperture coordinates based on lip rounding/spread/closure
  const lipGeom = useMemo(() => {
    switch (activeLips) {
      case 'closed':
        return { upperY: 120, lowerY: 124, protrudeX: 52, spreadNote: 'Khép kín' };
      case 'labiodental':
        return { upperY: 112, lowerY: 121, protrudeX: 54, spreadNote: 'Răng trên – Môi dưới' };
      case 'rounded':
        return { upperY: 112, lowerY: 132, protrudeX: 43, spreadNote: 'Chu tròn' };
      case 'spread':
        return { upperY: 111, lowerY: 131, protrudeX: 57, spreadNote: 'Dẹt rộng' };
      case 'open':
        return { upperY: 108, lowerY: 144, protrudeX: 55, spreadNote: 'Mở hàm rộng' };
      default:
        return { upperY: 112, lowerY: 135, protrudeX: 55, spreadNote: 'Tự nhiên' };
    }
  }, [activeLips]);

  // Smooth anatomical SVG path for the tongue body (from floor of mouth -> tip -> blade -> body -> root -> epiglottis)
  const tonguePath = useMemo(() => {
    const [tx, ty] = activePose.tip;
    const [bx, by] = activePose.blade;
    const [dx, dy] = activePose.body;
    const [rx, ry] = activePose.root;
    const mid1X = (tx + bx) / 2;
    const mid1Y = (ty + by) / 2;
    const mid2X = (bx + dx) / 2;
    const mid2Y = (by + dy) / 2;
    return [
      `M 106 184`,
      `Q 92 162 ${tx.toFixed(1)} ${ty.toFixed(1)}`,
      `Q ${mid1X.toFixed(1)} ${mid1Y.toFixed(1)} ${bx.toFixed(1)} ${by.toFixed(1)}`,
      `Q ${mid2X.toFixed(1)} ${mid2Y.toFixed(1)} ${dx.toFixed(1)} ${dy.toFixed(1)}`,
      `Q ${(dx + 22).toFixed(1)} ${dy.toFixed(1)} ${rx.toFixed(1)} ${ry.toFixed(1)}`,
      `L 234 218`,
      `Q 168 206 106 184 Z`,
    ].join(' ');
  }, [activePose]);

  const velumPath = spec.nasal
    ? 'M 192 75 Q 214 86 226 112 Q 232 102 222 82 Q 208 70 192 75 Z'
    : 'M 192 75 Q 222 76 244 92 Q 238 80 220 72 Q 204 68 192 75 Z';

  const contactPoint = spec.contact !== 'none' ? CONTACT_ANCHORS[spec.contact] : null;
  const transitionCls = reducedMotion ? '' : 'transition-all duration-300 ease-out';

  return (
    <div className="space-y-3 rounded-2xl border border-slate-200/90 bg-slate-50/90 p-3.5 dark:border-slate-800 dark:bg-slate-900/70">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <div className="text-[11px] font-extrabold uppercase tracking-wider text-indigo-600 dark:text-indigo-400">
            Sơ đồ Sagittal Khoang Miệng Tương tác
          </div>
          <div className="text-xs font-semibold text-slate-600 dark:text-slate-300">
            {spec.manner} · <span className="text-slate-500 dark:text-slate-400">Môi: {lipGeom.spreadNote}</span>
          </div>
        </div>
        <button
          type="button"
          onClick={onPlayArticulation}
          className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3 py-1.5 text-xs font-bold text-white shadow-sm hover:bg-indigo-700"
        >
          <Play className={`h-3 w-3 fill-current ${isAnimating ? 'animate-pulse' : ''}`} />
          <span>{spec.glideEnd ? 'Mô phỏng Glide' : 'Mô phỏng phát âm'}</span>
        </button>
      </div>

      {/* Interactive Sagittal SVG */}
      <div className="relative overflow-hidden rounded-xl border border-slate-200 bg-white p-2 dark:border-slate-700 dark:bg-slate-950">
        <svg viewBox="0 0 360 270" className="mx-auto h-auto w-full max-w-[360px]" role="img" aria-label={`Biểu đồ cấu âm ${phoneme.symbol}`}>
          <defs>
            <linearGradient id="zopa-tongue-grad" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stopColor="#fb7185" />
              <stop offset="100%" stopColor="#e11d48" />
            </linearGradient>
            <linearGradient id="zopa-cavity-grad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#eef2ff" />
              <stop offset="100%" stopColor="#f8fafc" />
            </linearGradient>
          </defs>

          {/* Cranium / Head Profile Backdrop */}
          <path
            d="M 88 26 C 176 14 274 42 294 128 L 294 252 L 214 252 L 214 196 L 86 196 C 68 188 64 166 72 146 L 62 134 L 74 114 L 54 90 L 76 58 Z"
            fill="url(#zopa-cavity-grad)"
            className="dark:opacity-15"
            stroke="#cbd5e1"
            strokeWidth="1.5"
          />

          {/* Nasal Cavity */}
          <path
            d="M 88 66 Q 156 38 232 62 Q 252 78 250 112 L 236 112 Q 232 82 192 75 Q 134 72 90 78 Z"
            fill={spec.nasal ? 'rgba(14, 165, 233, 0.16)' : 'rgba(148, 163, 184, 0.12)'}
            stroke="#94a3b8"
            strokeWidth="1.2"
          />
          <text x="155" y="56" fontSize="9" fill="#64748b" fontWeight="700">
            Khoang mũi
          </text>

          {/* Hard Palate & Alveolar Ridge */}
          <path
            d="M 84 102 Q 104 94 116 90 Q 154 74 192 75"
            fill="none"
            stroke="#475569"
            strokeWidth="3.5"
            strokeLinecap="round"
          />
          <text x="130" y="72" fontSize="8.5" fill="#475569" fontWeight="700">
            Ngạc cứng
          </text>

          {/* Velum / Soft Palate (drops open for nasals /m, n, ŋ/) */}
          <path d={velumPath} fill="#fca5a5" stroke="#e11d48" strokeWidth="1.3" className={transitionCls} />
          <text x="206" y="70" fontSize="8.5" fill="#be123c" fontWeight="700">
            Ngạc mềm
          </text>

          {/* Upper & Lower Incisor Teeth */}
          <path d="M 78 103 L 84 103 L 83 118 L 77 118 Z" fill="#ffffff" stroke="#64748b" strokeWidth="1.2" />
          <path
            d={`M 80 ${lipGeom.lowerY - 12} L 86 ${lipGeom.lowerY - 12} L 85 ${lipGeom.lowerY + 1} L 79 ${lipGeom.lowerY + 1} Z`}
            fill="#ffffff"
            stroke="#64748b"
            strokeWidth="1.2"
            className={transitionCls}
          />

          {/* Upper & Lower Lips (Animated rounding / spread / closure / labiodental) */}
          <path
            d={`M 68 98 Q ${lipGeom.protrudeX} ${lipGeom.upperY - 6} 66 ${lipGeom.upperY + 3} Q 76 ${lipGeom.upperY + 2} 76 105 Z`}
            fill="#fda4af"
            stroke="#e11d48"
            strokeWidth="1.3"
            className={transitionCls}
          />
          <path
            d={`M 74 ${lipGeom.lowerY + 14} Q ${lipGeom.protrudeX} ${lipGeom.lowerY + 4} 68 ${lipGeom.lowerY - 2} Q 77 ${lipGeom.lowerY} 78 ${lipGeom.lowerY + 10} Z`}
            fill="#fda4af"
            stroke="#e11d48"
            strokeWidth="1.3"
            className={transitionCls}
          />

          {/* Pharynx & Larynx Wall */}
          <path d="M 262 110 L 262 246" stroke="#475569" strokeWidth="2.5" strokeLinecap="round" />
          <path d="M 232 216 L 232 246" stroke="#475569" strokeWidth="2.5" strokeLinecap="round" />

          {/* Animated Airflow Stream */}
          {spec.nasal ? (
            <path
              d="M 248 210 Q 248 142 238 96 Q 214 66 144 64 Q 98 66 64 78"
              fill="none"
              stroke="#0284c7"
              strokeWidth="2.4"
              strokeDasharray="5 4"
              className={isAnimating && !reducedMotion ? 'animate-pulse' : ''}
            />
          ) : activeLips !== 'closed' ? (
            <path
              d="M 246 210 Q 246 142 204 106 Q 146 96 86 116 L 34 122"
              fill="none"
              stroke={voicedOverride ? '#10b981' : '#0ea5e9'}
              strokeWidth="2"
              strokeDasharray="5 4"
              className={isAnimating && !reducedMotion ? 'animate-pulse' : ''}
            />
          ) : null}

          {/* Animated Tongue Body */}
          <path
            d={tonguePath}
            fill="url(#zopa-tongue-grad)"
            fillOpacity="0.88"
            stroke="#9f1239"
            strokeWidth="1.8"
            className={transitionCls}
          />

          {/* Articulator Landmarks: Tip, Blade, Body, Root */}
          {[
            { pt: activePose.tip, label: 'Đầu', color: '#fef08a' },
            { pt: activePose.blade, label: 'Mặt', color: '#bae6fd' },
            { pt: activePose.body, label: 'Thân', color: '#ddd6fe' },
            { pt: activePose.root, label: 'Cuống', color: '#fbcfe8' },
          ].map((part) => (
            <g key={part.label} className={transitionCls}>
              <circle
                cx={part.pt[0]}
                cy={part.pt[1]}
                r="4"
                fill={part.color}
                stroke="#881337"
                strokeWidth="1.2"
              />
              <text
                x={part.pt[0]}
                y={part.pt[1] + 12}
                textAnchor="middle"
                fontSize="8"
                fontWeight="800"
                fill="#ffffff"
              >
                {part.label}
              </text>
            </g>
          ))}

          {/* Active Contact Point Highlight */}
          {contactPoint && (
            <g>
              <circle
                cx={contactPoint.x}
                cy={contactPoint.y}
                r={isAnimating && !reducedMotion ? 11 : 8}
                fill="rgba(245, 158, 11, 0.25)"
                stroke="#d97706"
                strokeWidth="1.8"
                className={isAnimating && !reducedMotion ? 'animate-ping' : ''}
              />
              <circle cx={contactPoint.x} cy={contactPoint.y} r="4.5" fill="#f59e0b" />
            </g>
          )}

          {/* Glottis / Vocal Fold Vibration Wave Indicator */}
          <g transform="translate(226, 224)">
            <rect
              x="-6"
              y="-10"
              width="48"
              height="24"
              rx="6"
              fill={voicedOverride ? '#ecfdf5' : '#f1f5f9'}
              stroke={voicedOverride ? '#10b981' : '#94a3b8'}
              strokeWidth="1.2"
            />
            {voicedOverride ? (
              <path
                d="M 0 2 Q 5 -6 10 2 T 20 2 T 30 2 T 38 2"
                fill="none"
                stroke="#059669"
                strokeWidth="2.2"
                className={!reducedMotion ? 'animate-pulse' : ''}
              />
            ) : (
              <line x1="2" y1="2" x2="36" y2="2" stroke="#64748b" strokeWidth="2" strokeDasharray="3 2" />
            )}
          </g>
          <text x="275" y="229" fontSize="9" fontWeight="700" fill={voicedOverride ? '#059669' : '#64748b'}>
            {voicedOverride ? 'Dây thanh RUNG' : 'Không rung'}
          </text>
        </svg>
      </div>

      {/* Vocal Fold Vibration Toggle + Articulation Metadata */}
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <button
          type="button"
          onClick={onToggleVoiced}
          aria-pressed={voicedOverride}
          className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-1.5 font-bold transition ${
            voicedOverride
              ? 'border-emerald-300 bg-emerald-50 text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-200'
              : 'border-slate-300 bg-white text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
          }`}
        >
          <Activity className="h-3.5 w-3.5" />
          <span>{voicedOverride ? 'Hữu thanh (Voiced · Rung dây thanh)' : 'Vô thanh (Voiceless · Không rung)'}</span>
        </button>

        {spec.cognate && onSelectCognate && (
          <button
            type="button"
            onClick={() => onSelectCognate(spec.cognate!)}
            className="rounded-xl border border-indigo-200 bg-indigo-50 px-2.5 py-1.5 text-[11px] font-bold text-indigo-700 hover:bg-indigo-100 dark:border-indigo-800 dark:bg-indigo-950/50 dark:text-indigo-300"
          >
            So sánh cặp {spec.cognate} →
          </button>
        )}
      </div>

      {contactPoint && (
        <div className="flex items-center justify-between rounded-xl bg-amber-50/80 px-3 py-1.5 text-[11px] font-semibold text-amber-900 dark:bg-amber-950/30 dark:text-amber-200">
          <span>Điểm cấu âm: {contactPoint.label}</span>
          <span>{spec.nasal ? 'Luồng hơi qua mũi' : 'Luồng hơi qua miệng'}</span>
        </div>
      )}
    </div>
  );
};

function parseMinimalPairs(rawList?: RawMinimalPair[]): ParsedMinimalPair[] {
  if (!Array.isArray(rawList)) return [];
  const out: ParsedMinimalPair[] = [];
  for (const item of rawList) {
    if (Array.isArray(item)) {
      const w1 = String(item[0] ?? '').trim();
      const w2 = String(item[1] ?? '').trim();
      if (w1 && w2) {
        out.push({
          word1: w1,
          word2: w2,
          ipa1: item[2] ? String(item[2]).trim() : undefined,
          ipa2: item[3] ? String(item[3]).trim() : undefined,
        });
      }
    } else if (typeof item === 'string') {
      const parts = item.split(/[–—\-/]/).map((s) => s.trim()).filter(Boolean);
      if (parts.length >= 2) {
        out.push({ word1: parts[0], word2: parts[1] });
      }
    } else if (item && typeof item === 'object') {
      const w1 = String(item.word1 ?? item.a ?? '').trim();
      const w2 = String(item.word2 ?? item.b ?? '').trim();
      if (w1 && w2) {
        out.push({
          word1: w1,
          word2: w2,
          ipa1: item.ipa1 ? String(item.ipa1).trim() : undefined,
          ipa2: item.ipa2 ? String(item.ipa2).trim() : undefined,
        });
      }
    }
  }
  return out;
}

function formatIpaSlash(raw?: string): string {
  const s = (raw || '').trim();
  if (!s) return '';
  if (s.startsWith('/') && s.endsWith('/')) return s;
  return `/${s.replace(/^\/+|\/+$/g, '')}/`;
}

const FOCUS_RING =
  'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 focus-visible:ring-offset-2 dark:focus-visible:ring-offset-slate-900';

export const PronunciationStudioPage: React.FC = () => {
  const { reducedMotion: prefReducedMotion } = useLearnerPreferences();
  const osReducedMotion = usePrefersReducedMotion();
  const reducedMotion = prefReducedMotion || osReducedMotion;
  const [phonemes, setPhonemes] = useState<IpaPhoneme[]>([]);
  const [selected, setSelected] = useState<IpaPhoneme | null>(null);
  const [accent, setAccent] = useState<PreferredAccent>('UK');
  const [ipaCategory, setIpaCategory] = useState<'all' | 'monophthongs' | 'diphthongs' | 'consonants'>('all');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Interactive Sagittal Articulation animation + voiced wave toggle
  const [voicedOverride, setVoicedOverride] = useState<boolean>(true);
  const [isAnimatingArticulation, setIsAnimatingArticulation] = useState<boolean>(false);
  const [glideProgress, setGlideProgress] = useState<number>(0);

  // Word & Sentence Practice
  const [wordInput, setWordInput] = useState('pronunciation');
  const [sentenceInput, setSentenceInput] = useState('');
  const [breakdown, setBreakdown] = useState<WordBreakdown | null>(null);
  const [analyzing, setAnalyzing] = useState(false);

  // Real MediaRecorder + Self-Replay comparison (NO fabricated phoneme scores)
  const [recState, setRecState] = useState<'idle' | 'recording' | 'recorded' | 'error'>('idle');
  const [recSeconds, setRecSeconds] = useState(0);
  const [recLevel, setRecLevel] = useState(0);
  const [recError, setRecError] = useState<string | null>(null);
  const [recordedUrl, setRecordedUrl] = useState<string>('');

  // Minimal pairs IPA lookup + interactive listening discrimination quiz
  const [pairIpaMap, setPairIpaMap] = useState<Record<string, string>>({});
  const [challengePairIdx, setChallengePairIdx] = useState(0);
  const [challengeTarget, setChallengeTarget] = useState<0 | 1>(0);
  const [challengePicked, setChallengePicked] = useState<0 | 1 | null>(null);
  const [challengeStats, setChallengeStats] = useState({ correct: 0, total: 0 });

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const mediaStreamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const timerRef = useRef<number | null>(null);
  const rafRef = useRef<number>(0);
  const glideTimerRef = useRef<number | null>(null);
  const animTimeoutRef = useRef<number | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const selfAudioRef = useRef<HTMLAudioElement | null>(null);

  const stopRecordingHardware = useCallback((discard = false) => {
    if (timerRef.current) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
    if (rafRef.current) {
      window.cancelAnimationFrame(rafRef.current);
      rafRef.current = 0;
    }
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== 'inactive') {
      try {
        if (discard) {
          mediaRecorderRef.current.ondataavailable = null;
          mediaRecorderRef.current.onstop = null;
        }
        mediaRecorderRef.current.stop();
      } catch {
        // ignore
      }
    }
    if (mediaStreamRef.current) {
      mediaStreamRef.current.getTracks().forEach((t) => t.stop());
      mediaStreamRef.current = null;
    }
    if (audioCtxRef.current) {
      void audioCtxRef.current.close().catch(() => {});
      audioCtxRef.current = null;
    }
    setRecLevel(0);
  }, []);

  const loadPhonemes = useCallback(() => {
    setLoading(true);
    setError(null);
    apiGet<{ phonemes?: IpaPhoneme[] }>('/api/ipa/phonemes')
      .then((res) => {
        const list = res.phonemes || [];
        setPhonemes(list);
        if (list.length > 0) setSelected((prev) => prev || list[0]);
      })
      .catch((err) => {
        setError(err instanceof Error ? err.message : 'Không thể tải bảng 44 âm IPA.');
      })
      .finally(() => {
        setLoading(false);
      });
  }, []);

  // Register cleanup with zopaAudio.registerExternalStopper('pronunciation-studio', ...) & stopAll()
  useEffect(() => {
    loadPhonemes();
    const unregister = zopaAudio.registerExternalStopper('pronunciation-studio', () => {
      if (selfAudioRef.current) {
        selfAudioRef.current.pause();
        selfAudioRef.current.currentTime = 0;
      }
      setIsAnimatingArticulation(false);
    });
    return () => {
      unregister();
      zopaAudio.stopAll();
      stopRecordingHardware(true);
      if (glideTimerRef.current) window.clearInterval(glideTimerRef.current);
      if (animTimeoutRef.current) window.clearTimeout(animTimeoutRef.current);
      if (selfAudioRef.current) {
        selfAudioRef.current.pause();
        selfAudioRef.current.removeAttribute('src');
        selfAudioRef.current.load();
        selfAudioRef.current = null;
      }
    };
  }, [loadPhonemes, stopRecordingHardware]);

  const activeSpec = useMemo<PhonemeArticulationSpec>(() => {
    const key = normalizePhonemeKey(selected?.symbol || 'ə');
    return ARTICULATION_SPECS[key] || ARTICULATION_SPECS['ə'];
  }, [selected?.symbol]);

  useEffect(() => {
    setVoicedOverride(activeSpec.voiced);
    setGlideProgress(0);
    setSentenceInput(activeSpec.sampleSentence);
  }, [activeSpec]);

  const parsedMinimalPairs = useMemo(() => parseMinimalPairs(selected?.minimal_pairs), [selected]);

  // Hydrate IPA transcriptions for the selected phoneme's minimal pairs
  useEffect(() => {
    if (parsedMinimalPairs.length === 0) return;
    const words = Array.from(
      new Set(parsedMinimalPairs.flatMap((p) => [p.word1.toLowerCase(), p.word2.toLowerCase()]))
    );
    let alive = true;
    apiPost<{ ipa?: Record<string, string> }>('/api/ipa/batch', { words })
      .then((res) => {
        if (!alive || !res?.ipa) return;
        setPairIpaMap((prev) => ({ ...prev, ...res.ipa }));
      })
      .catch(() => {});
    return () => {
      alive = false;
    };
  }, [parsedMinimalPairs]);

  // Reset listening discrimination challenge when switching phoneme
  useEffect(() => {
    setChallengePairIdx(0);
    setChallengeTarget(Math.random() < 0.5 ? 0 : 1);
    setChallengePicked(null);
  }, [selected?.id]);

  useEffect(() => {
    return () => {
      if (recordedUrl) URL.revokeObjectURL(recordedUrl);
    };
  }, [recordedUrl]);

  const grouped = useMemo(() => {
    const monophthongs: IpaPhoneme[] = [];
    const diphthongs: IpaPhoneme[] = [];
    const consonants: IpaPhoneme[] = [];
    for (const p of phonemes) {
      const cat = String(p.type || p.category || '').toLowerCase();
      if (cat.includes('diph')) diphthongs.push(p);
      else if (cat.includes('mono') || cat.includes('short') || cat.includes('long') || cat === 'vowel')
        monophthongs.push(p);
      else consonants.push(p);
    }
    return { monophthongs, diphthongs, consonants };
  }, [phonemes]);

  const getFirstExampleWord = (p: IpaPhoneme): string => {
    const first = p.example_words?.[0];
    if (!first) return '';
    return typeof first === 'string' ? first : String(first.word || '');
  };

  const practiceTargetWord = selected ? getFirstExampleWord(selected) : wordInput.trim() || 'pronunciation';

  const triggerArticulationAnimation = (wordToSpeak?: string) => {
    if (glideTimerRef.current) {
      window.clearInterval(glideTimerRef.current);
      glideTimerRef.current = null;
    }
    setIsAnimatingArticulation(true);
    setGlideProgress(0);

    if (activeSpec.glideEnd && !reducedMotion) {
      let step = 0;
      glideTimerRef.current = window.setInterval(() => {
        step += 1;
        const t = Math.min(1, step / 12);
        setGlideProgress(t);
        if (t >= 1 && glideTimerRef.current) {
          window.clearInterval(glideTimerRef.current);
          glideTimerRef.current = null;
        }
      }, 65);
    } else if (activeSpec.glideEnd) {
      setGlideProgress(1);
    }

    if (wordToSpeak) {
      void zopaAudio.playWord(wordToSpeak, accent, 0.85);
    }
    if (animTimeoutRef.current) window.clearTimeout(animTimeoutRef.current);
    animTimeoutRef.current = window.setTimeout(() => {
      setIsAnimatingArticulation(false);
      animTimeoutRef.current = null;
    }, 1100);
  };

  const handleSelectPhoneme = (p: IpaPhoneme) => {
    setSelected(p);
    setGlideProgress(0);
    const ex = getFirstExampleWord(p);
    if (ex) {
      void zopaAudio.playWord(ex, accent);
    }
  };

  const handleSelectCognate = (cognateSymbol: string) => {
    const cleanCog = cognateSymbol.replace(/^\/+|\/+$/g, '').trim();
    const match = phonemes.find((p) => p.symbol.replace(/^\/+|\/+$/g, '').trim() === cleanCog);
    if (match) handleSelectPhoneme(match);
  };

  const handleAnalyzeWord = async (e: React.FormEvent) => {
    e.preventDefault();
    const clean = wordInput.trim();
    if (!clean) return;
    setAnalyzing(true);
    try {
      const res = await apiGet<WordBreakdown>(`/api/ipa/breakdown/${encodeURIComponent(clean)}`);
      setBreakdown(res);
      void zopaAudio.playWord(clean, accent, 0.8);
    } catch {
      setBreakdown(null);
    } finally {
      setAnalyzing(false);
    }
  };

  const startRecording = async () => {
    zopaAudio.stopAll();
    if (selfAudioRef.current) {
      selfAudioRef.current.pause();
    }
    setRecError(null);
    if (typeof navigator === 'undefined' || !navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
      setRecState('error');
      setRecError('Trình duyệt không hỗ trợ ghi âm MediaRecorder.');
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      mediaStreamRef.current = stream;
      chunksRef.current = [];
      const mr = new MediaRecorder(stream);
      mediaRecorderRef.current = mr;

      mr.ondataavailable = (ev) => {
        if (ev.data && ev.data.size > 0) chunksRef.current.push(ev.data);
      };
      mr.onstop = () => {
        const blob = new Blob(chunksRef.current, { type: mr.mimeType || 'audio/webm' });
        if (recordedUrl) URL.revokeObjectURL(recordedUrl);
        const url = URL.createObjectURL(blob);
        setRecordedUrl(url);
        setRecState('recorded');
        stopRecordingHardware();
      };

      const AC = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      if (AC) {
        const ctx = new AC();
        if (ctx.state === 'suspended') {
          void ctx.resume().catch(() => {});
        }
        audioCtxRef.current = ctx;
        const src = ctx.createMediaStreamSource(stream);
        const analyser = ctx.createAnalyser();
        analyser.fftSize = 256;
        src.connect(analyser);
        const buf = new Uint8Array(analyser.frequencyBinCount);
        const tickLevel = () => {
          analyser.getByteTimeDomainData(buf);
          let sum = 0;
          for (let i = 0; i < buf.length; i++) {
            const v = (buf[i] - 128) / 128;
            sum += v * v;
          }
          const rms = Math.sqrt(sum / buf.length);
          setRecLevel(rms < 0.004 ? 0 : Math.min(100, Math.round(rms * 260)));
          rafRef.current = window.requestAnimationFrame(tickLevel);
        };
        rafRef.current = window.requestAnimationFrame(tickLevel);
      }

      setRecSeconds(0);
      setRecState('recording');
      timerRef.current = window.setInterval(() => {
        setRecSeconds((s) => s + 1);
      }, 1000);
      mr.start();
    } catch (err) {
      stopRecordingHardware();
      setRecState('error');
      setRecError(err instanceof Error ? err.message : 'Không được cấp quyền micro để ghi âm.');
    }
  };

  const stopRecording = () => {
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== 'inactive') {
      mediaRecorderRef.current.stop();
    } else {
      stopRecordingHardware();
    }
  };

  const playMyRecording = () => {
    if (!recordedUrl) return;
    zopaAudio.stopAll();
    if (selfAudioRef.current) {
      selfAudioRef.current.pause();
    }
    const audio = new Audio(recordedUrl);
    selfAudioRef.current = audio;
    void audio.play().catch(() => {});
  };

  const sentenceTokens = useMemo(
    () => sentenceInput.trim().split(/\s+/).filter(Boolean).slice(0, 28),
    [sentenceInput]
  );

  const renderTileGroup = (title: string, colorClass: string, items: IpaPhoneme[], colsClass: string) => (
    <div className="space-y-2">
      <div className="flex items-center justify-between">
        <h2 className={`text-xs font-extrabold uppercase tracking-wider ${colorClass}`}>{title}</h2>
        <span className="font-mono text-[11px] text-slate-400">{items.length} âm</span>
      </div>
      <div className={`grid gap-2 ${colsClass}`}>
        {items.map((p) => {
          const isAct = selected?.id === p.id;
          const ex = getFirstExampleWord(p);
          return (
            <button
              key={p.id}
              type="button"
              onClick={() => handleSelectPhoneme(p)}
              aria-pressed={isAct}
              className={`relative flex flex-col items-center justify-center overflow-hidden rounded-xl border px-2 py-2 transition-colors ${FOCUS_RING} ${
                isAct
                  ? 'border-indigo-500/80 text-indigo-800 dark:border-indigo-400/80 dark:text-indigo-200'
                  : 'border-slate-200/80 bg-slate-50/70 text-slate-800 hover:border-indigo-300 dark:border-slate-800 dark:bg-slate-800/40 dark:text-slate-100'
              }`}
            >
              {isAct &&
                (reducedMotion ? (
                  <span
                    aria-hidden="true"
                    className="pointer-events-none absolute inset-0 rounded-xl border-2 border-indigo-500 bg-indigo-50 shadow-sm dark:border-indigo-400 dark:bg-indigo-950/60"
                  />
                ) : (
                  <motion.span
                    layoutId="ipa-phoneme-liquid-pill"
                    aria-hidden="true"
                    transition={ZOPA_MOTION_TOKENS.spring.tab}
                    className="pointer-events-none absolute inset-0 rounded-xl border-2 border-indigo-500 bg-indigo-50/90 shadow-sm dark:border-indigo-400 dark:bg-indigo-950/70"
                  />
                ))}
              <span className="relative z-10 font-mono text-lg font-extrabold">{p.symbol}</span>
              <span className="relative z-10 mt-0.5 max-w-full truncate text-[11px] text-slate-500 dark:text-slate-400">{ex}</span>
            </button>
          );
        })}
      </div>
    </div>
  );

  return (
    <div className="space-y-5">
      {/* 1. Header + Liquid Glass UK/US Accent Selector + Concise US Accent Difference Callout */}
      <div className="aurora-glass space-y-4 rounded-2xl p-5">
        <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-center">
          <div>
            <span className="mb-2 inline-flex items-center gap-1.5 rounded-full border border-cyan-200 bg-cyan-50 px-3 py-1 text-xs font-bold text-cyan-700 dark:border-cyan-800 dark:bg-cyan-950/60 dark:text-cyan-300">
              <AudioWaveform className="h-3.5 w-3.5" />
              Articulated IPA Studio · 44 Âm Vị + Sơ Đồ Khoang Miệng Động
            </span>
            <h1 className="text-xl font-extrabold text-slate-900 sm:text-2xl dark:text-white">
              Phòng Luyện Phát Âm 44 Âm IPA (UK / US + Sagittal Vocal-Tract)
            </h1>
            <p className="mt-1 text-xs text-slate-500 sm:text-sm dark:text-slate-400">
              Chọn âm ở bảng 44 âm vị bên dưới, quan sát sơ đồ khoang miệng Sagittal và đối chiếu giọng nói của bạn.
            </p>
          </div>

          <div className="flex shrink-0 items-center gap-2.5">
            <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">Giọng ưu tiên:</span>
            <div className="inline-flex items-center rounded-2xl border border-slate-200/80 bg-white/75 p-1 backdrop-blur-md dark:border-slate-700/80 dark:bg-slate-900/75">
              {(['UK', 'US'] as const).map((acc) => {
                const active = accent === acc;
                return (
                  <button
                    key={acc}
                    type="button"
                    onClick={() => setAccent(acc)}
                    aria-pressed={active}
                    className={`relative rounded-xl px-4 py-1.5 text-xs font-extrabold transition-colors ${FOCUS_RING} ${
                      active ? 'text-white' : 'text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white'
                    }`}
                  >
                    {active &&
                      (reducedMotion ? (
                        <span
                          aria-hidden="true"
                          className="absolute inset-0 rounded-xl bg-gradient-to-r from-indigo-600 to-cyan-600 shadow-sm"
                        />
                      ) : (
                        <motion.span
                          layoutId="ipa-accent-liquid-pill"
                          aria-hidden="true"
                          transition={ZOPA_MOTION_TOKENS.spring.tab}
                          className="absolute inset-0 rounded-xl bg-gradient-to-r from-indigo-600 to-cyan-600 shadow-sm"
                        />
                      ))}
                    <span className="relative z-10">{acc === 'UK' ? '🇬🇧 UK (RP)' : '🇺🇸 US (GenAm)'}</span>
                  </button>
                );
              })}
            </div>
          </div>
        </div>

        {/* Concise US vs UK RP Difference Callout */}
        <div className="flex items-start gap-2.5 rounded-2xl border border-sky-200/80 bg-sky-50/75 p-3.5 text-xs text-sky-900 dark:border-sky-900/50 dark:bg-sky-950/35 dark:text-sky-200">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-sky-600 dark:text-sky-400" />
          <div className="space-y-1">
            <div className="font-bold">Chuẩn 44 âm UK RP &amp; Điểm khác biệt nhanh khi chuyển giọng Mỹ (US)</div>
            <p className="leading-relaxed opacity-90">
              Bảng 44 âm dùng chuẩn <strong>UK RP</strong> (12 nguyên âm đơn, 8 nguyên âm đôi, 24 phụ âm). Ở giọng{' '}
              <strong>Mỹ (US)</strong>: có âm <em>rhotic</em> <code>/r/</code> sau nguyên âm (<em>car /kɑːr/</em>,{' '}
              <em>bird /bɜːrd/</em>), <code>/ɒ/ → /ɑː/</code> (<em>hot, lot</em>), âm vỗ lưỡi <em>flap</em>{' '}
              <code>/ɾ/</code> cho <code>t/d</code> giữa hai nguyên âm (<em>water, better</em>), và hiện tượng{' '}
              <em>cot–caught</em> hợp nhất <code>/ɑː/</code>–<code>/ɔː/</code> ở nhiều vùng Mỹ.
            </p>
          </div>
        </div>
      </div>

      {error && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-300">
          <span>{error}</span>
          <button
            type="button"
            onClick={loadPhonemes}
            className={`inline-flex items-center gap-1 rounded-lg bg-rose-600 px-3 py-1 font-bold text-white hover:bg-rose-700 ${FOCUS_RING}`}
          >
            <RefreshCw className="h-3 w-3" />
            Thử lại
          </button>
        </div>
      )}

      {/* 2. COMPLETE 44-PHONEME CHART IMMEDIATELY BELOW HEADER */}
      <section data-ipa-section="chart-top" className="zopa-card space-y-4 p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-extrabold text-slate-900 dark:text-white">
              Bảng 44 Âm Vị IPA (Bấm chọn âm để luyện bên dưới)
            </h2>
            <p className="text-[11px] text-slate-500 dark:text-slate-400">
              12 Nguyên âm đơn · 8 Nguyên âm đôi · 24 Phụ âm
            </p>
          </div>

          {/* Sliding Liquid Glass Category Filter Tabs */}
          <div
            role="tablist"
            aria-label="Lọc nhóm âm IPA"
            className="inline-flex flex-wrap items-center gap-1 rounded-2xl border border-slate-200/80 bg-slate-100/80 p-1 backdrop-blur-md dark:border-slate-800 dark:bg-slate-900/80"
          >
            {[
              { id: 'all' as const, label: `Tất cả ${phonemes.length || 44}` },
              { id: 'monophthongs' as const, label: `Nguyên âm đơn (${grouped.monophthongs.length || 12})` },
              { id: 'diphthongs' as const, label: `Nguyên âm đôi (${grouped.diphthongs.length || 8})` },
              { id: 'consonants' as const, label: `Phụ âm (${grouped.consonants.length || 24})` },
            ].map((cat) => {
              const active = ipaCategory === cat.id;
              return (
                <button
                  key={cat.id}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  onClick={() => setIpaCategory(cat.id)}
                  className={`relative rounded-xl px-3 py-1.5 text-xs font-bold transition-colors ${FOCUS_RING} ${
                    active ? 'text-slate-900 dark:text-white' : 'text-slate-500 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white'
                  }`}
                >
                  {active &&
                    (reducedMotion ? (
                      <span
                        aria-hidden="true"
                        className="absolute inset-0 rounded-xl bg-white shadow-sm dark:bg-slate-800"
                      />
                    ) : (
                      <motion.span
                        layoutId="ipa-category-liquid-pill"
                        aria-hidden="true"
                        transition={ZOPA_MOTION_TOKENS.spring.tab}
                        className="absolute inset-0 rounded-xl bg-white shadow-sm dark:bg-slate-800"
                      />
                    ))}
                  <span className="relative z-10">{cat.label}</span>
                </button>
              );
            })}
          </div>
        </div>

        {loading ? (
          <div className="flex items-center justify-center gap-2 py-12 text-sm text-slate-500">
            <Loader2 className="h-5 w-5 animate-spin text-indigo-500" />
            <span>Đang tải 44 âm IPA...</span>
          </div>
        ) : (
          <div className="space-y-4">
            {(ipaCategory === 'all' || ipaCategory === 'monophthongs') &&
              renderTileGroup(
                '12 Nguyên âm đơn (Monophthongs)',
                'text-indigo-600 dark:text-indigo-400',
                grouped.monophthongs,
                'grid-cols-4 sm:grid-cols-6 md:grid-cols-12'
              )}
            {(ipaCategory === 'all' || ipaCategory === 'diphthongs') &&
              renderTileGroup(
                '8 Nguyên âm đôi (Diphthongs)',
                'text-cyan-600 dark:text-cyan-400',
                grouped.diphthongs,
                'grid-cols-4 sm:grid-cols-8'
              )}
            {(ipaCategory === 'all' || ipaCategory === 'consonants') &&
              renderTileGroup(
                '24 Phụ âm (Consonants)',
                'text-emerald-600 dark:text-emerald-400',
                grouped.consonants,
                'grid-cols-4 sm:grid-cols-6 md:grid-cols-12'
              )}
          </div>
        )}
      </section>

      {/* 3. COMFORTABLE WIDE SELECTED PHONEME WORKSPACE BELOW THE CHART */}
      {selected && (
        <section data-ipa-section="workspace" className="surface-paper rounded-2xl p-5 shadow-sm sm:p-6">
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            {/* Left: Single Sound / Word Focus + Animated Sagittal Guide + Record + Self-Replay */}
            <div className="space-y-5 lg:col-span-6">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-3">
                  <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-cyan-600 font-mono text-3xl font-extrabold text-white shadow-sm">
                    {selected.symbol}
                  </div>
                  <div>
                    <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-[11px] font-bold text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300">
                      {selected.name_vi || selected.type || 'IPA'}
                    </span>
                    <div className="mt-1 text-2xl font-extrabold text-slate-900 dark:text-white">
                      {practiceTargetWord}
                    </div>
                  </div>
                </div>

                {/* UK / US Listen Buttons */}
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      triggerArticulationAnimation();
                      void zopaAudio.playWord(practiceTargetWord, 'UK', 1.0);
                    }}
                    className={`inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-2 text-xs font-bold text-white hover:bg-indigo-700 ${FOCUS_RING}`}
                  >
                    <Volume2 className="h-3.5 w-3.5" />
                    Nghe UK
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      triggerArticulationAnimation();
                      void zopaAudio.playWord(practiceTargetWord, 'US', 1.0);
                    }}
                    className={`inline-flex items-center gap-1.5 rounded-xl bg-cyan-600 px-3.5 py-2 text-xs font-bold text-white hover:bg-cyan-700 ${FOCUS_RING}`}
                  >
                    <Volume2 className="h-3.5 w-3.5" />
                    Nghe US
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      triggerArticulationAnimation();
                      void zopaAudio.playWord(practiceTargetWord, accent, 0.65);
                    }}
                    className={`rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-bold text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 ${FOCUS_RING}`}
                  >
                    Chậm 0.65x
                  </button>
                </div>
              </div>

              {/* Interactive Animated SVG Sagittal Vocal-Tract Articulation Diagram */}
              <SagittalVocalTractSvg
                phoneme={selected}
                spec={activeSpec}
                voicedOverride={voicedOverride}
                onToggleVoiced={() => setVoicedOverride((v) => !v)}
                isAnimating={isAnimatingArticulation}
                glideProgress={glideProgress}
                onPlayArticulation={() => triggerArticulationAnimation(practiceTargetWord)}
                onSelectCognate={handleSelectCognate}
                reducedMotion={reducedMotion}
              />

              <div className="space-y-1 rounded-xl border border-emerald-200 bg-emerald-50/80 p-3.5 dark:border-emerald-900/50 dark:bg-emerald-950/30">
                <div className="flex items-center gap-1.5 text-xs font-bold text-emerald-700 dark:text-emerald-300">
                  <Lightbulb className="h-4 w-4" />
                  <span>Hướng dẫn đặt lưỡi &amp; môi</span>
                </div>
                <p className="text-xs leading-relaxed text-slate-700 dark:text-slate-200">
                  {selected.tongue_lip_guide_vi || activeSpec.placeVi}
                </p>
              </div>
            </div>

            {/* Right: Minimal Pairs + Discrimination Quiz + Recording Comparison */}
            <div className="space-y-4 lg:col-span-6">
              {/* Real MediaRecorder + Self-Replay Box */}
              <div className="space-y-3 rounded-2xl border border-slate-200 bg-slate-50/80 p-4 dark:border-slate-800 dark:bg-slate-800/40">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="flex items-center gap-2">
                    {recState !== 'recording' ? (
                      <button
                        type="button"
                        onClick={() => void startRecording()}
                        className={`inline-flex items-center gap-2 rounded-xl bg-rose-600 px-4 py-2.5 text-xs font-extrabold text-white shadow-sm hover:bg-rose-700 ${FOCUS_RING}`}
                      >
                        <Mic className="h-4 w-4" />
                        <span>{recState === 'recorded' ? 'Ghi âm lại' : 'Bắt đầu ghi âm'}</span>
                      </button>
                    ) : (
                      <button
                        type="button"
                        onClick={stopRecording}
                        className={`inline-flex items-center gap-2 rounded-xl bg-slate-900 px-4 py-2.5 text-xs font-extrabold text-white dark:bg-rose-600 ${FOCUS_RING}`}
                      >
                        <Square className="h-4 w-4 fill-current" />
                        <span>Dừng ghi ({recSeconds}s)</span>
                      </button>
                    )}

                    {recordedUrl && recState !== 'recording' && (
                      <button
                        type="button"
                        onClick={playMyRecording}
                        className={`inline-flex items-center gap-1.5 rounded-xl border border-emerald-300 bg-emerald-50 px-4 py-2.5 text-xs font-extrabold text-emerald-800 hover:bg-emerald-100 dark:border-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-200 ${FOCUS_RING}`}
                      >
                        <Play className="h-3.5 w-3.5 fill-current" />
                        <span>Nghe lại giọng của tôi</span>
                      </button>
                    )}
                  </div>

                  <span className="font-mono text-xs text-slate-500">
                    {recState === 'recording'
                      ? 'Đang thu âm trực tiếp...'
                      : recState === 'recorded'
                        ? `Đã ghi (${recSeconds}s)`
                        : 'Chờ bấm để cấp quyền micro'}
                  </span>
                </div>

                {/* Live Mic Level Bar (real RMS when recording, 0 when idle/silent) */}
                <div className="space-y-1">
                  <div className="h-2 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-700">
                    <div
                      className="h-full rounded-full bg-rose-500 transition-all duration-75"
                      style={{ width: `${recState === 'recording' ? recLevel : 0}%` }}
                    />
                  </div>
                </div>

                {recError && (
                  <div className="rounded-xl bg-rose-500/10 p-2.5 text-xs font-semibold text-rose-700 dark:text-rose-300">
                    {recError}
                  </div>
                )}

                <div className="flex items-start gap-2 rounded-xl border border-amber-200/80 bg-amber-50/70 p-2.5 text-[11px] text-amber-900 dark:border-amber-900/50 dark:bg-amber-950/30 dark:text-amber-200">
                  <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                  <span>
                    Trạng thái trung thực: Bạn tự nghe lại bản thu và đối chiếu với giọng mẫu UK/US.
                    Hệ thống không hiển thị điểm phần trăm phát âm giả lập khi chưa có bộ chấm âm vị chuyên dụng.
                  </span>
                </div>
              </div>

              {selected.example_words && selected.example_words.length > 0 && (
                <div className="space-y-2">
                  <div className="text-xs font-bold text-slate-600 dark:text-slate-300">
                    Từ minh họa (bấm để nghe):
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {selected.example_words.map((item, idx) => {
                      const w = typeof item === 'string' ? item : String(item.word || '');
                      const ipa = typeof item === 'string' ? '' : String(item.ipa || '');
                      return (
                        <button
                          key={idx}
                          type="button"
                          onClick={() => void zopaAudio.playWord(w, accent)}
                          className={`inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-bold text-slate-800 hover:border-indigo-400 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100 ${FOCUS_RING}`}
                        >
                          <Volume2 className="h-3 w-3 text-indigo-500" />
                          <span>{w}</span>
                          {ipa && <span className="font-mono text-[10px] text-slate-400">{ipa}</span>}
                        </button>
                      );
                    })}
                  </div>
                </div>
              )}

              {parsedMinimalPairs.length > 0 && (
                <div className="space-y-3">
                  <div className="text-xs font-bold text-slate-600 dark:text-slate-300">
                    Cặp từ tối thiểu (Minimal Pairs · {parsedMinimalPairs.length} cặp):
                  </div>
                  <div className="space-y-2">
                    {parsedMinimalPairs.map((mp, idx) => {
                      const ipa1 = formatIpaSlash(mp.ipa1 || pairIpaMap[mp.word1.toLowerCase()]);
                      const ipa2 = formatIpaSlash(mp.ipa2 || pairIpaMap[mp.word2.toLowerCase()]);
                      return (
                        <div
                          key={`${mp.word1}_${mp.word2}_${idx}`}
                          className="grid grid-cols-11 items-center gap-1.5 rounded-xl border border-slate-200/80 bg-slate-50/70 px-3 py-2.5 text-xs dark:border-slate-800 dark:bg-slate-800/40"
                        >
                          <div className="col-span-5 flex flex-col gap-1">
                            <div className="flex items-baseline gap-1.5">
                              <span className="font-extrabold text-indigo-700 dark:text-indigo-300">{mp.word1}</span>
                              {ipa1 && <span className="font-mono text-[11px] text-slate-500 dark:text-slate-400">{ipa1}</span>}
                            </div>
                            <div className="flex items-center gap-1">
                              <button
                                type="button"
                                onClick={() => void zopaAudio.playWord(mp.word1, 'UK')}
                                className={`inline-flex items-center gap-0.5 rounded-md bg-indigo-500/15 px-1.5 py-0.5 text-[10px] font-bold text-indigo-700 hover:bg-indigo-500/25 dark:text-indigo-300 ${FOCUS_RING}`}
                              >
                                <Volume2 className="h-2.5 w-2.5" />
                                UK
                              </button>
                              <button
                                type="button"
                                onClick={() => void zopaAudio.playWord(mp.word1, 'US')}
                                className={`inline-flex items-center gap-0.5 rounded-md bg-slate-200/80 px-1.5 py-0.5 text-[10px] font-bold text-slate-700 hover:bg-slate-300/80 dark:bg-slate-700 dark:text-slate-200 ${FOCUS_RING}`}
                              >
                                <Volume2 className="h-2.5 w-2.5" />
                                US
                              </button>
                            </div>
                          </div>

                          <div className="col-span-1 text-center font-mono text-[11px] font-bold text-slate-400">vs</div>

                          <div className="col-span-5 flex flex-col items-end gap-1 text-right">
                            <div className="flex items-baseline justify-end gap-1.5">
                              {ipa2 && <span className="font-mono text-[11px] text-slate-500 dark:text-slate-400">{ipa2}</span>}
                              <span className="font-extrabold text-cyan-700 dark:text-cyan-300">{mp.word2}</span>
                            </div>
                            <div className="flex items-center justify-end gap-1">
                              <button
                                type="button"
                                onClick={() => void zopaAudio.playWord(mp.word2, 'UK')}
                                className={`inline-flex items-center gap-0.5 rounded-md bg-cyan-500/15 px-1.5 py-0.5 text-[10px] font-bold text-cyan-700 hover:bg-cyan-500/25 dark:text-cyan-300 ${FOCUS_RING}`}
                              >
                                <Volume2 className="h-2.5 w-2.5" />
                                UK
                              </button>
                              <button
                                type="button"
                                onClick={() => void zopaAudio.playWord(mp.word2, 'US')}
                                className={`inline-flex items-center gap-0.5 rounded-md bg-slate-200/80 px-1.5 py-0.5 text-[10px] font-bold text-slate-700 hover:bg-slate-300/80 dark:bg-slate-700 dark:text-slate-200 ${FOCUS_RING}`}
                              >
                                <Volume2 className="h-2.5 w-2.5" />
                                US
                              </button>
                            </div>
                          </div>
                        </div>
                      );
                    })}
                  </div>

                  {/* Listening Discrimination Quiz (Hear Word A vs Word B -> Pick which played) */}
                  {(() => {
                    const activePair = parsedMinimalPairs[challengePairIdx % parsedMinimalPairs.length];
                    if (!activePair) return null;
                    const targetWord = challengeTarget === 0 ? activePair.word1 : activePair.word2;
                    const isAnswered = challengePicked !== null;
                    const isRight = challengePicked === challengeTarget;
                    return (
                      <div className="space-y-3 rounded-2xl border border-indigo-200/80 bg-indigo-50/60 p-3.5 dark:border-indigo-900/60 dark:bg-indigo-950/30">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex items-center gap-1.5 text-xs font-extrabold text-indigo-800 dark:text-indigo-200">
                            <Headphones className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
                            <span>Listening Discrimination (Nghe &amp; Phân biệt)</span>
                          </div>
                          <span className="font-mono text-[11px] font-bold text-indigo-700 dark:text-indigo-300">
                            Đúng: {challengeStats.correct}/{challengeStats.total}
                          </span>
                        </div>

                        <div className="flex flex-wrap items-center gap-2">
                          <button
                            type="button"
                            onClick={() => void zopaAudio.playWord(targetWord, accent, 0.92)}
                            className={`inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-2 text-xs font-extrabold text-white shadow-sm hover:bg-indigo-700 ${FOCUS_RING}`}
                          >
                            <Play className="h-3.5 w-3.5 fill-current" />
                            <span>Nghe từ bí ẩn ({accent})</span>
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              setChallengePairIdx((i) => (i + 1) % parsedMinimalPairs.length);
                              setChallengeTarget(Math.random() < 0.5 ? 0 : 1);
                              setChallengePicked(null);
                            }}
                            className={`inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-bold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 ${FOCUS_RING}`}
                          >
                            <RefreshCw className="h-3 w-3" />
                            <span>Cặp khác</span>
                          </button>
                        </div>

                        <div className="grid grid-cols-2 gap-2">
                          {([0, 1] as const).map((optIdx) => {
                            const w = optIdx === 0 ? activePair.word1 : activePair.word2;
                            const wIpa = formatIpaSlash(pairIpaMap[w.toLowerCase()]);
                            const pickedThis = challengePicked === optIdx;
                            const correctThis = challengeTarget === optIdx;
                            return (
                              <button
                                key={optIdx}
                                type="button"
                                disabled={isAnswered}
                                onClick={() => {
                                  const ok = optIdx === challengeTarget;
                                  setChallengePicked(optIdx);
                                  setChallengeStats((s) => ({
                                    correct: s.correct + (ok ? 1 : 0),
                                    total: s.total + 1,
                                  }));
                                  zopaBus.emitEvent(ok ? 'answer_correct' : 'answer_incorrect', {
                                    source: 'minimal_pair_quiz',
                                    targetWord,
                                  });
                                }}
                                className={`flex flex-col items-center justify-center rounded-xl border px-3 py-2.5 text-center transition-colors ${FOCUS_RING} ${
                                  isAnswered
                                    ? correctThis
                                      ? 'border-emerald-500 bg-emerald-50 text-emerald-800 dark:border-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-200'
                                      : pickedThis
                                        ? 'border-rose-500 bg-rose-50 text-rose-800 dark:border-rose-700 dark:bg-rose-950/50 dark:text-rose-200'
                                        : 'border-slate-200 bg-white/60 opacity-60 dark:border-slate-700 dark:bg-slate-900/60'
                                    : 'border-slate-200 bg-white hover:border-indigo-400 dark:border-slate-700 dark:bg-slate-900'
                                }`}
                              >
                                <span className="text-sm font-extrabold">{w}</span>
                                {isAnswered && wIpa && <span className="font-mono text-[10px] opacity-80">{wIpa}</span>}
                              </button>
                            );
                          })}
                        </div>

                        {isAnswered && (
                          <div
                            className={`flex items-center gap-2 rounded-xl px-3 py-2 text-xs font-bold ${
                              isRight
                                ? 'bg-emerald-500/15 text-emerald-800 dark:text-emerald-200'
                                : 'bg-rose-500/15 text-rose-800 dark:text-rose-200'
                            }`}
                          >
                            {isRight ? <CheckCircle2 className="h-4 w-4 shrink-0" /> : <XCircle className="h-4 w-4 shrink-0" />}
                            <span>
                              {isRight
                                ? `Chính xác! Từ bạn vừa nghe là "${targetWord}".`
                                : `Chưa đúng — âm thanh vừa phát là "${targetWord}". Hãy bấm UK/US ở trên để nghe lại sự khác biệt.`}
                            </span>
                          </div>
                        )}
                      </div>
                    );
                  })()}
                </div>
              )}
            </div>
          </div>
        </section>
      )}

      {/* Word + Sentence Practice Workspace */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {/* Word Phonics & Syllable Breakdown */}
        <form onSubmit={handleAnalyzeWord} className="zopa-card space-y-3 p-4">
          <div className="text-xs font-extrabold uppercase tracking-wider text-indigo-600 dark:text-indigo-400">
            Luyện Từ Đơn (Word Breakdown &amp; Âm tiết)
          </div>
          <div className="flex flex-col gap-2 sm:flex-row">
            <div className="relative flex-1">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
              <input
                type="text"
                value={wordInput}
                onChange={(e) => setWordInput(e.target.value)}
                placeholder="Nhập từ tiếng Anh để tách âm tiết & xem IPA..."
                className="w-full rounded-xl border border-slate-200 bg-white py-2 pl-9 pr-3 text-xs text-slate-900 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-white"
              />
            </div>
            <button
              type="submit"
              disabled={analyzing}
              className={`inline-flex items-center justify-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-bold text-white hover:bg-indigo-700 disabled:opacity-60 ${FOCUS_RING}`}
            >
              {analyzing ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Volume2 className="h-3.5 w-3.5" />}
              <span>Phân tích &amp; Đọc chậm</span>
            </button>
          </div>

          {breakdown && (
            <div className="flex flex-wrap items-center gap-2 rounded-xl bg-slate-50 p-3 text-xs dark:bg-slate-800/60">
              <span className="font-mono font-bold text-indigo-600 dark:text-indigo-400">
                UK: {breakdown.ipa_uk || '—'} · US: {breakdown.ipa_us || '—'}
              </span>
              {breakdown.syllables && breakdown.syllables.length > 0 && (
                <span className="rounded-lg bg-white px-2 py-0.5 font-mono text-slate-700 dark:bg-slate-900 dark:text-slate-200">
                  {breakdown.syllables.join(' · ')}
                </span>
              )}
              {breakdown.meaning_vi && <span className="text-slate-600 dark:text-slate-300">({breakdown.meaning_vi})</span>}
            </div>
          )}
        </form>

        {/* Sentence Practice */}
        <div className="zopa-card space-y-3 p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="text-xs font-extrabold uppercase tracking-wider text-cyan-600 dark:text-cyan-400">
              Luyện Đọc Cả Câu (Sentence Practice · {selected?.symbol || '/ə/'})
            </div>
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={() => void zopaAudio.playTts(sentenceInput, accent, 1.0)}
                disabled={!sentenceInput.trim()}
                className={`inline-flex items-center gap-1 rounded-lg bg-cyan-600 px-3 py-1 text-xs font-bold text-white hover:bg-cyan-700 disabled:opacity-50 ${FOCUS_RING}`}
              >
                <Volume2 className="h-3.5 w-3.5" />
                <span>Đọc cả câu ({accent})</span>
              </button>
              <button
                type="button"
                onClick={() => void zopaAudio.playTts(sentenceInput, accent, 0.75)}
                disabled={!sentenceInput.trim()}
                className={`rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-bold text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 ${FOCUS_RING}`}
              >
                Chậm 0.75x
              </button>
            </div>
          </div>

          <input
            type="text"
            value={sentenceInput}
            onChange={(e) => setSentenceInput(e.target.value)}
            placeholder="Nhập câu luyện phát âm..."
            className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 focus:border-cyan-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-white"
          />

          {sentenceTokens.length > 0 && (
            <div className="flex flex-wrap gap-1.5">
              {sentenceTokens.map((tok, ti) => (
                <button
                  key={`${tok}-${ti}`}
                  type="button"
                  onClick={() => {
                    const cleanTok = tok.replace(/[^A-Za-z'-]/g, '');
                    if (cleanTok) {
                      setWordInput(cleanTok);
                      void zopaAudio.playWord(cleanTok, accent, 0.9);
                    }
                  }}
                  className="rounded-lg border border-slate-200 bg-slate-50 px-2 py-1 text-xs font-semibold text-slate-700 hover:border-cyan-400 hover:text-cyan-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                  title="Bấm để nghe riêng từ này"
                >
                  {tok}
                </button>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default PronunciationStudioPage;
