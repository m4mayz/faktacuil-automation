# CTA emoji dan deskripsi YouTube

Aturan D-081, disetujui Akmal. Berlaku untuk upload baru; jangan edit metadata video yang sudah di-upload tanpa permintaan. Ini aturan operator berdasarkan pengamatan Akmal di ShortTime, bukan setting API untuk memilih animasi YouTube. Jangan menjanjikan semua template di bawah sudah diuji langsung di YouTube.

## Pilih target sebelum menulis CTA

1. Cocokkan topik dominan dengan animasi di `YT_LIKE_EMOJI` (`faktacuil/faktacuil.py`). Gunakan emoji yang tersedia saja; anjing memakai tapak kaki 🐾, bukan 🐶. Golf memakai ⛳ sebagai padanan bola golf karena tidak ada emoji bola golf.
2. Kalau tidak ada target yang cocok, pakai 😂 dan template comedy, walaupun topik video jauh dari komedi. 💡 hanya untuk topik edukasi/sains yang memang cocok, bukan fallback semua video fakta.
3. Tulis objek/reaksi CTA sesuai target: kucing ↔ 🐱, tapak kaki anjing ↔ 🐾, ketawa ↔ 😂. Source yang punya CTA tidak membebaskan review ini; pertahankan target source kalau cocok dengan aturan tersebut, bukan menyalin emoji sembarang.
4. Gunakan target yang sama untuk `cta_scene.emoji`, kalimat CTA, dan tema deskripsi/hashtag. Review pasangan ini sebelum approval naskah dan sekali lagi sebelum upload.

## Deskripsi bergaya ShortTime

Untuk CTA `emoji`/`emoji_question`/`emoji_subscribe`, pakai satu baris frasa English yang menonjolkan tema animasi + emoji terkait, baris kosong, lalu hanya hashtag tema dari template. Jangan gabungkan blok hashtag format lama (`#faktaunik #faktamenarik`, hashtag topik isi video, atau blok shorts/fyp/viral); arahan gabungan sebelumnya dibatalkan Akmal. Hashtag seperti `#golfshorts` atau `#comedyshorts` yang memang ada di template tetap dipakai. Bukan ringkasan naskah yang ditempeli emoji atau ajakan like. Deskripsi boleh berbeda dari topik hanya untuk fallback comedy. Maksimal 5000 byte UTF-8, tanpa `<` atau `>`.

Template kerja berikut mencakup seluruh allowlist: 17 animasi like bertema yang file Lottie-nya dicek ada di `gstatic.com/youtube/img/lottie/custom_animated_like_icon/` (2026-12-14, D-085). Kolom Animasi YouTube adalah nama file tema itu; kata temanya (`learning`, `motorvehicle`, `americanfootball`, dan seterusnya) sudah ada di hashtag. Hoki 🏒 tidak ada animasinya, jadi topik hoki memakai fallback comedy. Kolom Hashtag adalah seluruh hashtag untuk deskripsi CTA emoji, tanpa tambahan blok lama. Variasi kata boleh selama tema dan target tetap cocok, kecuali template comedy yang sudah dikunci Akmal: pertahankan frasa dan hashtag pada tabel persis, jangan tulis ulang atau kembali menyalin ShortTime. Memakai 🐶/🐕 di teks deskripsi anjing tidak mengubah target CTA-nya: tetap 🐾.

| Emoji CTA | Tema | Animasi YouTube | Frasa deskripsi | Hashtag |
| --- | --- | --- | --- | --- |
| 💡 | edukasi/sains | `animated_like_learning_dark_v2` | Science Facts, Learning & Discoveries 💡 | #science #learning #education #discovery #sciencefacts #educationalshorts |
| 🎵 | musik | `animated_like_music_dark_v5` | Music, Songs & Musical Moments 🎵🎶 | #music #songs #musical #musicians #musicshorts |
| ✈️ | travel/tempat | `animated_like_travel_dark_v2` | Travel Destinations, Amazing Places & Hidden Gems ✈️🌍 | #travel #traveldestination #amazingplaces #hiddengems #tourism #travelshorts |
| 🛞 | kendaraan | `animated_like_motorvehicle_dark_v3` | Cars, Wheels & Motor Vehicle Moments 🛞🚗 | #cars #wheels #motorvehicle #automotive #carvideos #carshorts |
| 🍴 | masak/makanan | `animated_like_cooking_dark_v2` | Cooking, Food & Delicious Recipes 🍴🍽️ | #cooking #food #recipes #foodie #cookingvideos #foodshorts |
| 🐱 | kucing | `animated_like_cat_dark_v2` | Cute Cats, Funny Kittens & Cat Moments 🐱🐈 | #cat #cats #kitten #kittens #cutecats #funnycats #catlover #catvideos #catshorts |
| 🐾 | anjing | `animated_like_dog_dark_v2` | Cute Dogs, Funny Puppies & Hilarious Dog Moments 🐾🐶🐕 | #dog #dogs #puppy #puppies #cutedogs #funnydogs #doglover #dogvideos #pets #dogshorts |
| 😂 | komedi/fallback | `animated_like_comedy_dark_v3` | Unexpected Laughs, Silly Moments & Everyday Humor 😂🤣 A Little Comedy to Make You Smile | #comedy #funny #humor #laugh #funnymoments #comedyshorts |
| 😱 | horor | `animated_like_horror_dark_v2` | Horror, Scary Stories & Frightening Moments 😱 | #horror #scary #scarystories #frightening #horrorshorts |
| 📺 | TV | `animated_like_tv_dark_v4` | TV Shows, Television & TV Moments 📺 | #tv #television #tvshows #tvmoments #tvshorts |
| 🏀 | basket | `animated_like_basketball_dark_v2` | Basketball, Hoops & Basketball Highlights 🏀 | #basketball #hoops #basketballhighlights #basketballshorts #sports |
| 🏈 | American football | `animated_like_americanfootball_dark_v2` | American Football, Touchdowns & Football Highlights 🏈 | #americanfootball #touchdown #footballhighlights #footballshorts #sports |
| ⚽ | sepak bola | `animated_like_soccer_dark_v2` | Soccer, Football Skills & Match Highlights ⚽ | #soccer #football #footballskills #matchhighlights #footballshorts #sports |
| 🏏 | kriket | `animated_like_cricket_dark_v2` | Cricket, Batting & Cricket Highlights 🏏 | #cricket #batting #crickethighlights #cricketshorts #sports |
| ⚾ | baseball | `animated_like_baseball_dark_v2` | Baseball, Home Runs & Baseball Highlights ⚾ | #baseball #homerun #baseballhighlights #baseballshorts #sports |
| 🎾 | tenis | `animated_like_tennis_dark_v2` | Tennis, Rallies & Tennis Highlights 🎾 | #tennis #tennisplayer #tennishighlights #tennisshorts #sports |
| ⛳ | golf | `animated_like_golf_dark_v2` | Golf, Golf Balls & Golf Highlights ⛳ | #golf #golfball #golfhighlights #golfshorts #sports |

Kalau tidak memakai CTA emoji (`lucky`, `subscribe`, kuis, atau tanpa CTA), deskripsi tetap format ringkasan: 2–4 kalimat Indonesia, hook → jawaban singkat → kalimat seru/pertanyaan + 1 emoji terkait; baris baru `#faktaunik #faktamenarik`, 3–8 hashtag topik huruf kecil, lalu `#shorts #shortvideo #youtubeshorts #fyp #viral #viralshorts`. Jangan menambah CTA atau menggantinya otomatis hanya demi metadata.

## Judul dan metadata lain

- Judul harus jadi **hook** yang bikin orang ingin lanjut nonton, bukan sekadar ringkasan. **Target maksimal 40 karakter termasuk emoji** (D-093; batas teknis YouTube tetap 100). Tulis sendiri dalam bahasa Indonesia, Title Case (kata tugas seperti `demi` boleh huruf kecil), bukan copy source; detail objek/aksi dipakai kalau menguatkan hook. Akhiri dengan satu dari `❓`, `‼️`, atau `⁉️`: `❓` untuk pertanyaan biasa; `‼️` untuk pernyataan/peringatan tegas; `⁉️` untuk pertanyaan heran/mengejutkan. Jangan tumpuk ketiganya, tambahkan emoji lain, hashtag, `<`, atau `>`.
- Contoh: `Kenapa Kawat Kandang Ayam Dicat Hitam❓`, `Orang Ini Masuk Tungku demi Roti‼️`, `Kucing Punya Sembilan Nyawa⁉️`.
- `category_id`: `"24"` (Entertainment). Ini pilihan format channel dari Akmal, bukan klaim bahwa category memicu animasi.
- `language`: `"id"`. Tags tetap bahasa Indonesia, relevan ke isi video dan frasa pencarian, total ≤450 karakter. Deskripsi English bukan alasan mengganti bahasa video atau tags ke English.
- Keyword tren hanya yang relevan ke topik; boleh masuk tags/judul secara natural. Di deskripsi CTA emoji, jangan merusak tema target animasi demi keyword tren.

## Contoh fallback rumput laut

```json
{
  "title": "Jangan Asal Makan Rumput Laut yang Terdampar di Pantai‼️",
  "description": "Unexpected Laughs, Silly Moments & Everyday Humor 😂🤣 A Little Comedy to Make You Smile\n\n#comedy #funny #humor #laugh #funnymoments #comedyshorts",
  "tags": ["fakta unik", "rumput laut", "bull kelp", "rumput laut di pantai"],
  "category_id": "24",
  "language": "id"
}
```

Contoh ini pasangan CTA tertawa (`cta_scene.emoji: "😂"`), bukan perintah mengubah run rumput laut yang sudah tayang.
