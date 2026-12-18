// KAYÜ Mevzuat Asistanı - arayüz
// Sunucudan gelen yazılar her zaman textContent ile eklenir; böylece metnin içinden kod çalışamaz.
const $ = (id) => document.getElementById(id);
const DEPO = "kayu_sohbetler_v2";
const ORNEKLER = [
  ["Kaç gün gelmezsem dersten kalırım?", "Devam"],
  ["Ders notuma nasıl itiraz ederim?", "Sınav"],
  ["Çift anadal için ortalamam kaç olmalı?", "ÇAP"],
  ["Yaz okulunda en fazla kaç ders alabilirim?", "Yaz okulu"],
  ["Kaydımı nasıl dondururum?", "Kayıt"],
];
let sohbetler = oku();
let acik = null;      // ekrandaki sohbet
let bekliyor = false;

function oku() {
  try { return JSON.parse(localStorage.getItem(DEPO)) || []; } catch { return []; }
}
function kaydet() {
  try { localStorage.setItem(DEPO, JSON.stringify(sohbetler.slice(0, 30))); } catch { /* depo dolu: geçmiş kaydedilmez, sohbet sürer */ }
}
// Kısa yoldan HTML öğesi oluşturur: oge("p", {className: "x"}, "metin", baskaOge)
function oge(ad, ozellikler = {}, ...cocuklar) {
  const o = Object.assign(document.createElement(ad), ozellikler);
  o.append(...cocuklar);
  return o;
}

// ---------- Cevabı ekrana yazma ----------
// "**kalın**" ve "[1]" işaretlerini kalın yazıya ve tıklanabilir kaynak düğmesine çevirir
function satir(metin, kaynaklar) {
  return metin.split(/(\*\*.+?\*\*|\[\d+\])/).filter(Boolean).map((p) => {
    if (p.startsWith("**")) return oge("strong", {}, p.slice(2, -2));
    const no = /^\[(\d+)\]$/.exec(p)?.[1];
    const k = no && kaynaklar.find((x) => x.no === Number(no));
    if (no) return k ? oge("button", { className: "no", type: "button", ariaLabel: `Kaynak ${no}`, onclick: () => kaynakAc(k) }, no) : "";
    return p;
  });
}
function cevapOgesi(s) {
  const kutu = oge("article", { className: "cevap" });
  let liste = null;
  for (const ham of s.cevap.split("\n")) {
    const m = ham.trim();
    if (!m) { liste = null; continue; }
    const madde = /^(?:[-*•]|\d+\.)\s+(.*)/.exec(m);
    if (madde) {
      if (!liste) kutu.append((liste = oge("ul")));
      liste.append(oge("li", {}, ...satir(madde[1], s.kaynaklar)));
    } else {
      liste = null;
      kutu.append(oge("p", {}, ...satir(m.replace(/^#+\s*/, ""), s.kaynaklar)));
    }
  }
  if (s.dogrulanamayan.length || (s.bulundu && !s.kaynaklar.length))
    kutu.append(oge("p", { className: "uyari" }, "Bu cevabın bir bölümü belgede doğrulanamadı. Kullanmadan önce maddeyi kendin kontrol et."));
  if (s.kaynaklar.length)
    kutu.append(oge("div", { className: "kartlar" }, ...s.kaynaklar.map((k) =>
      oge("button", { className: "kart", type: "button", onclick: () => kaynakAc(k) },
        oge("span", { className: "no" }, String(k.no)),
        oge("span", {}, k.baslik || "Giriş", oge("small", {}, `${k.belge}, sayfa ${k.sayfa}`))))));
  const kopya = oge("button", { className: "sade", type: "button" }, "Kopyala");
  kopya.onclick = async () => {
    const kaynak = s.kaynaklar.map((k) => `[${k.no}] ${k.belge}, ${k.baslik}, s.${k.sayfa}`).join("\n");
    try { await navigator.clipboard.writeText(`${s.cevap}\n\n${kaynak}`.trim()); kopya.textContent = "Kopyalandı"; }
    catch { kopya.textContent = "Kopyalanamadı"; }
    setTimeout(() => (kopya.textContent = "Kopyala"), 1500);
  };
  kutu.append(oge("div", { className: "altbilgi" }, kopya, oge("span", {}, `Anlaşılan soru: ${s.anlasilan}`)));
  return kutu;
}

// ---------- Kaynak paneli ----------
function kaynakAc(k) {
  $("kBaslik").textContent = k.baslik || "Giriş";
  $("kBelge").textContent = `${k.belge}, sayfa ${k.sayfa}`;
  $("kPdf").href = `/belge/${encodeURIComponent(k.dosya)}#page=${k.sayfa}`;
  const metin = $("kMetin");
  metin.replaceChildren();
  for (const [sayfa, yazi] of Object.entries(k.sayfalar)) {
    const yer = yazi.indexOf(k.alinti);
    const p = oge("p");
    if (yer < 0) p.append(yazi);
    else p.append(yazi.slice(0, yer), oge("mark", {}, k.alinti), yazi.slice(yer + k.alinti.length));
    metin.append(oge("h3", {}, `Sayfa ${sayfa}`), p);
  }
  if (!metin.querySelector("mark")) metin.prepend(oge("p", {}, "Dayanılan cümle: ", oge("mark", {}, k.alinti)));
  $("kaynak").hidden = false;
  metin.querySelector("mark").scrollIntoView({ block: "center" });
}

// ---------- Sohbetler ----------
function ciz() {
  $("giris").hidden = Boolean(acik);
  $("baslik").textContent = acik?.ad || "Yeni sohbet";
  $("mesajlar").replaceChildren(...(acik?.mesajlar || []).flatMap((s) => [oge("div", { className: "soru" }, s.soru), cevapOgesi(s)]));
  menuCiz();
}
function menuCiz() {
  $("sohbetler").replaceChildren(...sohbetler.map((s) => oge("div", { className: s === acik ? "secili" : "" },
    oge("button", { className: "sade", type: "button", onclick: () => sohbetAc(s) }, s.ad),
    oge("button", { className: "sade", type: "button", ariaLabel: `${s.ad} sohbetini sil`, onclick: () => {
      if (bekliyor) return;
      sohbetler = sohbetler.filter((x) => x !== s);
      kaydet();
      if (s === acik) sohbetAc(null); else menuCiz();
    } }, "Sil"))));
}
function menuGoster(goster) {
  $("menu").classList.toggle("acik", goster);
  $("menuAc").setAttribute("aria-expanded", goster);
}
function sohbetAc(s) {
  if (bekliyor) return;
  acik = s;
  $("kaynak").hidden = true;
  menuGoster(false);
  ciz();
  $("akis").scrollTop = s ? $("akis").scrollHeight : 0;
  if (!s) $("soru").focus();
}

// ---------- Soru sorma ----------
async function sor(soru) {
  if (bekliyor || soru.length < 2) return;
  bekliyor = true;
  $("gonder").disabled = true;
  if (!acik) {
    acik = { ad: soru.slice(0, 60), mesajlar: [] };
    sohbetler.unshift(acik);
    ciz();
  }
  const durum = oge("p", { className: "durum" }, "Gönderiliyor");
  $("mesajlar").append(oge("div", { className: "soru" }, soru), durum);
  $("akis").scrollTop = $("akis").scrollHeight;
  try {
    const gecmis = acik.mesajlar.slice(-3).map(({ soru, cevap }) => ({ soru, cevap }));
    const yanit = await fetch("/api/sor", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ soru, gecmis }) });
    if (!yanit.ok) throw new Error("Sunucu soruyu kabul etmedi.");
    const okuyucu = yanit.body.pipeThrough(new TextDecoderStream()).getReader();
    let birikmis = "", sonuc = null;
    for (;;) {
      const { done, value } = await okuyucu.read();
      if (done) break;
      birikmis += value;
      const satirlar = birikmis.split("\n");
      birikmis = satirlar.pop();          // son satır yarım gelmiş olabilir
      for (const { tur, veri } of satirlar.filter(Boolean).map((s) => JSON.parse(s))) {
        if (tur === "durum") durum.textContent = veri;
        if (tur === "hata") throw new Error(veri);
        if (tur === "sonuc") sonuc = veri;
      }
    }
    if (!sonuc) throw new Error("Bağlantı yarıda kesildi. Yeniden dene.");
    acik.mesajlar.push(sonuc);
    durum.replaceWith(cevapOgesi(sonuc));
    kaydet();
  } catch (hata) {
    const mesaj = hata instanceof TypeError ? "Sunucuya ulaşılamadı. Çalıştığından emin ol." : hata.message;
    durum.replaceWith(oge("p", { className: "uyari" }, mesaj, " ",
      oge("button", { className: "sade", type: "button", onclick: (e) => { if (bekliyor) return; const p = e.target.parentElement; p.previousElementSibling.remove(); p.remove(); sor(soru); } }, "Yeniden dene")));
  } finally {
    bekliyor = false;
    $("gonder").disabled = false;
    menuCiz();
    $("soru").focus();
  }
}

// ---------- Düğmeler ----------
$("ornekler").append(...ORNEKLER.map(([soru, konu]) => oge("button", { type: "button", onclick: () => sor(soru) }, soru, oge("span", {}, konu))));
$("form").onsubmit = (e) => {
  e.preventDefault();
  const soru = $("soru").value.trim();
  if (bekliyor || soru.length < 2) return;
  $("soru").value = "";
  $("soru").style.height = "";
  sor(soru);
};
$("soru").onkeydown = (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); $("form").requestSubmit(); }
};
$("soru").oninput = (e) => { e.target.style.height = "auto"; e.target.style.height = `${e.target.scrollHeight}px`; };
$("yeni").onclick = () => sohbetAc(null);
$("kKapat").onclick = () => ($("kaynak").hidden = true);
$("menuAc").onclick = () => menuGoster(!$("menu").classList.contains("acik"));
$("akis").onclick = () => menuGoster(false);
document.addEventListener("keydown", (e) => { if (e.key === "Escape") { $("kaynak").hidden = true; menuGoster(false); } });

let belgeler = [];
function belgeCiz() {
  const aranan = $("bAra").value.toLocaleLowerCase("tr");
  const uyan = belgeler.filter((b) => b.belge.toLocaleLowerCase("tr").includes(aranan));
  $("bListe").replaceChildren(...(uyan.length
    ? uyan.map((b) => oge("li", {}, oge("a", { href: `/belge/${encodeURIComponent(b.dosya)}`, target: "_blank", rel: "noopener" }, b.belge)))
    : [oge("li", {}, "Bu adla bir belge yok.")]));
}
$("belgeAc").onclick = async () => {
  $("belgeler").showModal();
  try { if (!belgeler.length) belgeler = await (await fetch("/api/belgeler")).json(); belgeCiz(); }
  catch { $("bListe").replaceChildren(oge("li", {}, "Belge listesi alınamadı.")); }
};
$("bAra").oninput = belgeCiz;
$("bKapat").onclick = () => $("belgeler").close();
ciz();
