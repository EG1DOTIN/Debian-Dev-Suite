/**
 * Easy Hindi Typing — Offline Phonetic Transliteration Engine
 * Converts Hinglish (Romanized Hindi) to Devanagari script.
 * 100% Offline, Privacy-Focused & Free of External Dependencies.
 */

(function (global) {
  'use strict';

  // Consonant definitions with virama (half-consonant base)
  const CONSONANTS = {
    // Special conjuncts
    'ksh': 'क्ष',
    'tr': 'त्र',
    'gy': 'ज्ञ',
    'jny': 'ज्ञ',
    'shr': 'श्र',

    // Aspirated and complex consonants
    'kh': 'ख', 'gh': 'घ',
    'chh': 'छ', 'ch': 'च', 'jh': 'झ',
    'thh': 'ठ', 'dhh': 'ढ',
    'th': 'थ', 'dh': 'ध',
    'ph': 'फ', 'bh': 'भ',
    'sh': 'श', 'shh': 'ष',
    'rh': 'ढ़', 'dh_': 'ढ़',

    // Basic consonants
    'k': 'क', 'g': 'ग', 'ng': 'ङ',
    'j': 'ज', 'z': 'ज़',
    't': 'त', 'd': 'द', 'n': 'न',
    'p': 'प', 'f': 'फ़', 'b': 'ब', 'm': 'म',
    'y': 'य', 'r': 'र', 'l': 'ल', 'v': 'व', 'w': 'व',
    's': 'स', 'h': 'ह',
    'T': 'ट', 'D': 'ड', 'N': 'ण', 'R': 'ड़',
    'q': 'क़'
  };

  // Independent vowels (when starting a word or following another vowel)
  const INDEPENDENT_VOWELS = {
    'aa': 'आ', 'a': 'अ',
    'ee': 'ई', 'ii': 'ई', 'i': 'इ',
    'oo': 'ऊ', 'uu': 'ऊ', 'u': 'उ',
    'ri': 'ऋ', 'ree': 'ऋ',
    'ai': 'ऐ', 'e': 'ए',
    'au': 'औ', 'ou': 'औ', 'o': 'ओ',
    'am': 'अं', 'an': 'अं', 'ah': 'अः'
  };

  // Dependent vowel signs (matras applied to consonants)
  const MATRAS = {
    'aa': 'ा', 'a': '',
    'ee': 'ी', 'ii': 'ी', 'i': 'ि',
    'oo': 'ू', 'uu': 'ू', 'u': 'ु',
    'ree': 'ृ',
    'ai': 'ै', 'e': 'े',
    'au': 'ौ', 'ou': 'ौ', 'o': 'ो'
  };

  const VIRAMA = '्';
  const ANUSVARA = 'ं';
  const CHANDRABINDU = 'ँ';
  const VISARGA = 'ः';
  const NUKTA = '़';

  /**
   * Phonetic rule-based parser for Roman to Devanagari conversion
   */
  function phoneticConvert(input, opts) {
    if (!input) return '';
    const options = opts || {};
    // Preserve uppercase retroflex keys T, D, N, R while normalizing remaining letters
    let text = input.trim().replace(/[A-Z]/g, (ch) => ('TDNR'.includes(ch) ? ch : ch.toLowerCase()));
    let result = '';
    let i = 0;
    const len = text.length;

    while (i < len) {
      // 1. Try multi-char consonant matches (longest match first)
      let matchedConsonant = null;
      let matchLen = 0;

      const testPatterns = ['jny', 'ksh', 'shr', 'chh', 'shh', 'dhh', 'thh', 'kh', 'gh', 'ch', 'jh', 'th', 'dh', 'ph', 'bh', 'sh', 'rh', 'ng', 'gy', 'tr', 'T', 'D', 'N', 'R', 'k', 'g', 'c', 'j', 'z', 't', 'd', 'n', 'p', 'f', 'b', 'm', 'y', 'r', 'l', 'v', 'w', 's', 'h', 'q'];

      for (const pat of testPatterns) {
        if (text.startsWith(pat, i)) {
          matchedConsonant = CONSONANTS[pat] || (pat === 'c' ? 'क' : null);
          matchLen = pat.length;
          break;
        }
      }

      if (matchedConsonant) {
        i += matchLen;

        // Check if there's a following vowel or anusvara
        let matchedMatra = null;
        let matraLen = 0;

        const matraPatterns = ['ree', 'aa', 'ee', 'ii', 'oo', 'uu', 'ai', 'au', 'ou', 'a', 'i', 'u', 'e', 'o'];
        for (const mPat of matraPatterns) {
          if (text.startsWith(mPat, i)) {
            matchedMatra = MATRAS[mPat];
            matraLen = mPat.length;
            break;
          }
        }

        if (matchedMatra !== null) {
          // Consonant + Vowel
          result += matchedConsonant + matchedMatra;
          i += matraLen;

          // Check if anusvara follows (e.g. 'n' at end or before consonant, or 'm' before consonant)
          if (i < len && (text[i] === 'n' || text[i] === 'm')) {
            const nextIdx = i + 1;
            const isEnd = (nextIdx === len);
            const isConsonantFollower = (nextIdx < len && !['a','e','i','o','u'].includes(text[nextIdx].toLowerCase()));
            const nasalSlice = text.slice(i - matraLen, i + 1).toLowerCase();

            // If 'm' is at the very end of word, in Hindi it is usually 'म' (e.g. 'shyam' -> 'श्याम', 'pratham' -> 'प्रथम')
            if (text[i] === 'm' && isEnd) {
              // Don't treat as anusvara, let the next loop handle 'm' as consonant
            } else if (text[i] === 'n' && isEnd && ['ain', 'on', 'un'].includes(nasalSlice)) {
              // Nasalized final vowels like 'main', 'hain', 'kyun', 'auron' -> anusvara
              result += ANUSVARA;
              i++;
            } else if (isConsonantFollower) {
              // Before another consonant (e.g. 'hindi', 'mandir', 'champa') -> anusvara
              result += ANUSVARA;
              i++;
            }
          }
        } else {
          // Consonant without explicit vowel
          // If followed by another consonant or end of word:
          if (i < len) {
            // Next is consonant -> use halant (virama)
            result += matchedConsonant + VIRAMA;
          } else {
            // End of word -> standard inherently pronounced consonant (e.g. 'namast' -> 'नमस्ते', 'nam' -> 'नम')
            result += matchedConsonant;
          }
        }
        continue;
      }

      // 2. Try Independent Vowels
      let matchedVowel = null;
      let vowelLen = 0;

      const vowelPatterns = ['ree', 'ri', 'aa', 'ee', 'ii', 'oo', 'uu', 'ai', 'au', 'ou', 'am', 'an', 'ah', 'a', 'i', 'u', 'e', 'o'];
      for (const vPat of vowelPatterns) {
        if (text.startsWith(vPat, i)) {
          matchedVowel = INDEPENDENT_VOWELS[vPat];
          vowelLen = vPat.length;
          break;
        }
      }

      if (matchedVowel) {
        result += matchedVowel;
        i += vowelLen;
        continue;
      }

      // 3. Fallback: punctuation, numbers, spaces, unmapped chars
      result += text[i];
      i++;
    }

    return cleanDevanagari(result);
  }

  function isVowelChar(char) {
    const vowels = 'अआइईउऊऋएऐओऔ';
    return vowels.includes(char);
  }

  function cleanDevanagari(str) {
    // Clean up impossible conjuncts, double viramas, etc.
    return str
      .replace(/््+/g, '्')
      .replace(/्([ \t\n\r])/g, '$1') // remove trailing halant before space
      .replace(/्$/g, '');           // remove trailing halant at end of complete word
  }

  /**
   * Generates suggestions/candidates for a given Roman word
   * @param {string} word - The Roman word typed by the user
   * @returns {Array<string>} - Ranked list of candidates
   */
  function getSuggestions(word) {
    if (!word || !word.trim()) return [];

    const rawWord = word.trim();
    const cleanWord = rawWord.toLowerCase();
    const candidates = [];

    // 1. Direct dictionary match
    if (typeof HINDI_DICTIONARY !== 'undefined' && HINDI_DICTIONARY[cleanWord]) {
      const dictMatches = HINDI_DICTIONARY[cleanWord];
      for (const m of dictMatches) {
        if (!candidates.includes(m)) {
          candidates.push(m);
        }
      }
    }

    // 2. Check dictionary variants (e.g. without trailing 'h', 'n', 'a')
    if (typeof HINDI_DICTIONARY !== 'undefined') {
      const variations = [
        cleanWord + 'a',
        cleanWord.replace(/a$/, ''),
        cleanWord.replace(/n$/, 'an'),
        cleanWord.replace(/ee/g, 'i'),
        cleanWord.replace(/oo/g, 'u'),
        cleanWord.replace(/v/g, 'w'),
        cleanWord.replace(/w/g, 'v'),
        cleanWord.replace(/z/g, 'j'),
        cleanWord.replace(/f/g, 'ph')
      ];

      for (const v of variations) {
        if (HINDI_DICTIONARY[v]) {
          for (const m of HINDI_DICTIONARY[v]) {
            if (!candidates.includes(m) && candidates.length < 5) {
              candidates.push(m);
            }
          }
        }
      }
    }

    // 3. Phonetic Rule-based transliteration
    const phoneticBase = phoneticConvert(rawWord);
    if (phoneticBase && !candidates.includes(phoneticBase)) {
      candidates.push(phoneticBase);
    }

    // 4. Enhanced multi-candidate phonetic alternatives so users can pick "what it should be"
    // 4a. Drop medial halants (e.g. 'faayda': फ़ाय्दा -> फ़ायदा / फायदा)
    if (phoneticBase.includes(VIRAMA)) {
      const noHalant = phoneticBase.replace(/्/g, '');
      if (noHalant && !candidates.includes(noHalant)) {
        candidates.push(noHalant);
      }
    }
    // 4b. Nukta-free standard alternatives (e.g. फ़->फ, ज़->ज, क़->क, ड़->ड)
    if (/[फ़ज़क़ड़ढ़]/.test(phoneticBase)) {
      const deNukta = phoneticBase
        .replace(/फ़/g, 'फ')
        .replace(/ज़/g, 'ज')
        .replace(/क़/g, 'क')
        .replace(/ड़/g, 'ड')
        .replace(/ढ़/g, 'ढ');
      if (!candidates.includes(deNukta)) {
        candidates.push(deNukta);
      }
      if (deNukta.includes(VIRAMA)) {
        const cleanDeNukta = deNukta.replace(/्/g, '');
        if (!candidates.includes(cleanDeNukta)) {
          candidates.push(cleanDeNukta);
        }
      }
    }
    // 4c. Initial 'ri' -> 'ऋ' + common 'sh' -> 'ष' / 'shri' -> 'श्री' alternatives
    if (cleanWord.startsWith('ri') && phoneticBase.startsWith('रि')) {
      const rishiForm = 'ऋ' + phoneticBase.slice(2);
      if (!candidates.includes(rishiForm)) {
        candidates.push(rishiForm);
      }
      if (rishiForm.includes('श')) {
        const rishiRetro = rishiForm.replace(/श/g, 'ष');
        if (!candidates.includes(rishiRetro)) {
          candidates.push(rishiRetro);
        }
      }
    }
    if (cleanWord.startsWith('shri') && phoneticBase.startsWith('श्रि')) {
      const shriLong = 'श्री' + phoneticBase.slice(4);
      if (!candidates.includes(shriLong)) {
        candidates.push(shriLong);
      }
    }
    // 4d. Natural vowel-length alternatives for colloquial Hindi words
    if (cleanWord.endsWith('a') && phoneticBase.includes(VIRAMA)) {
      const noHalantAa = phoneticBase.replace(/्/g, '') + 'ा';
      if (!candidates.includes(noHalantAa)) {
        candidates.push(noHalantAa);
      }
      const deNuktaAa = noHalantAa.replace(/फ़/g, 'फ').replace(/ज़/g, 'ज').replace(/क़/g, 'क');
      if (!candidates.includes(deNuktaAa)) {
        candidates.push(deNuktaAa);
      }
    }
    if (cleanWord.endsWith('ar') && phoneticBase.endsWith('र') && phoneticBase.length >= 3) {
      const beforeLast = phoneticBase.slice(0, -1);
      if (!beforeLast.endsWith('ा') && !isVowelChar(beforeLast[beforeLast.length - 1])) {
        const withMedialAa = beforeLast + 'ा' + 'र';
        if (!candidates.includes(withMedialAa)) {
          candidates.push(withMedialAa);
        }
      }
    }
    if (cleanWord.endsWith('an') && phoneticBase.endsWith('न') && phoneticBase.length >= 3) {
      const beforeLast = phoneticBase.slice(0, -1);
      if (!beforeLast.endsWith('ा') && !isVowelChar(beforeLast[beforeLast.length - 1])) {
        const withMedialAa = beforeLast + 'ा' + 'न';
        if (!candidates.includes(withMedialAa)) {
          candidates.push(withMedialAa);
        }
        if (withMedialAa.startsWith('श्रि')) {
          const shriAan = 'श्री' + withMedialAa.slice(4);
          if (!candidates.includes(shriAan)) {
            candidates.push(shriAan);
          }
        }
      }
    }
    // 4e. Anusvara variations (बिंदु vs चन्द्रबिंदु)
    if (phoneticBase.includes(ANUSVARA)) {
      const chandra = phoneticBase.replace(/ं/g, CHANDRABINDU);
      if (!candidates.includes(chandra)) {
        candidates.push(chandra);
      }
    }

    // 4f. Long vs short final vowel variations (never append 'ा' to an independent vowel like 'अ')
    if (cleanWord.endsWith('a') && phoneticBase.length > 0 && !phoneticBase.endsWith('ा') && !isVowelChar(phoneticBase[phoneticBase.length - 1])) {
      const withAa = phoneticBase + 'ा';
      if (!candidates.includes(withAa)) {
        candidates.push(withAa);
      }
    }

    // 5. Always offer the literal Roman word as an English option (at end)
    if (!candidates.includes(rawWord)) {
      candidates.push(rawWord);
    }

    return candidates.slice(0, 10);
  }

  // Export to global scope
  const EasyHindi = {
    transliterate: phoneticConvert,
    getSuggestions: getSuggestions
  };

  if (typeof window !== 'undefined') {
    window.EasyHindi = EasyHindi;
  }
  if (typeof global !== 'undefined') {
    global.EasyHindi = EasyHindi;
  }
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = EasyHindi;
  }
})(typeof window !== 'undefined' ? window : globalThis);
