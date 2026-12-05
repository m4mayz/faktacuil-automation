import {useEffect, useState} from 'react';
import type {LottieAnimationData} from '@remotion/lottie';
import {continueRender, delayRender, staticFile} from 'remotion';

// Dimuat sekali per src; dipakai emoji CTA FaktaCuil.
export const useLottieJson = (src?: string): LottieAnimationData | null => {
  const [data, setData] = useState<LottieAnimationData | null>(null);
  // delayRender cuma kalau src ada: CTA emoji statis nggak perlu nunggu fetch
  const [handle] = useState<number | null>(() => (src ? delayRender(`emoji ${src}`) : null));
  useEffect(() => {
    if (!src) {
      return;
    }
    fetch(staticFile(src))
      .then((response) => response.json())
      .then((json: LottieAnimationData) => {
        // Server bisa balikin HTML/JSON lain: tanpa `layers` bukan Lottie, biar CTA pakai fallback statis.
        if (!Array.isArray((json as {layers?: unknown}).layers)) {
          console.error(`emoji ${src} bukan Lottie valid (nggak ada layers)`);
          if (handle !== null) {
            continueRender(handle);
          }
          return;
        }
        setData(json);
        if (handle !== null) {
          continueRender(handle);
        }
      })
      .catch((error) => {
        // File emoji rusak/hilang: emoji-nya dilewat, render jangan sampai nge-hang.
        console.error(`emoji ${src} gagal dimuat`, error);
        if (handle !== null) {
          continueRender(handle);
        }
      });
  }, [src, handle]);
  return data;
};
