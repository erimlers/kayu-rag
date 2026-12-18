// KAYÜ Mevzuat Asistanı - arayüz
// Sunucudan gelen yazılar her zaman textContent ile eklenir; böylece metnin içinden kod çalışamaz.
const $ = (id) => document.getElementById(id);
const DEPO = "kayu_sohbetler_v2";
// Her konu: ad, simge (SVG çizgisi), örnek sorular
const KONULAR = [
  ["Sınav ve not", "M5 3h10l4 4v14H5zM8 12l2.5 2.5L16 9", ["Ders notuma nasıl itiraz ederim?", "Tek ders sınavına kimler girebilir?", "Mazeret sınavı için nasıl başvururum?"]],
  ["Devam ve kayıt", "M4 6h16v14H4zM4 10h16M8 3v4M16 3v4", ["Kaç gün gelmezsem dersten kalırım?", "Kaydımı nasıl dondururum?", "Ders kaydını kaçırırsam ne yapabilirim?"]],
  ["Geçiş ve çift anadal", "M4 8h15l-4-4M20 16H5l4 4", ["Çift anadal için ortalamam kaç olmalı?", "Kurum içi yatay geçişin şartları neler?", "Yan dalı bırakırsam ne olur?"]],
  ["Staj ve iş yeri", "M3 8h18v12H3zM9 8V4h6v4M3 13h18", ["Stajda devamsızlık hakkım ne kadar?", "Stajda sigortamı kim yapar?", "İşletmede mesleki eğitim kaç AKTS?"]],
  ["Yaz okulu ve muafiyet", "M12 8a4 4 0 100 8 4 4 0 000-8M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5L19 19M19 5l-1.5 1.5M6.5 17.5L5 19", ["Yaz okulunda en fazla kaç ders alabilirim?", "Önceki okulumdaki dersleri nasıl saydırırım?", "Yabancı dil muafiyet sınavından kaç almalıyım?"]],
  ["Yüksek lisans", "M2 9l10-5 10 5-10 5zM6 11v5c3 3 9 3 12 0v-5", ["Tezli yüksek lisans en fazla kaç yarıyıl sürer?", "Doktora yeterlikte kaç hakkım var?", "Tez savunmasında düzeltme verilirse ne olur?"]],
];
const ADIMLAR = ["Sorunu anlıyorum", "İlgili maddeleri arıyorum", "Cevabı yazıp alıntıları belgede kontrol ediyorum"];
const DEVAM_SORULARI = ["Bunun istisnası var mı?", "Nereye başvurmalıyım?", "Peki yüksek lisansta?"];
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

// Altta kısa süre görünen bildirim
let bildirimSuresi;
function bildir(metin) {
  $("bildirim").textContent = metin;
  $("bildirim").classList.add("acik");
  clearTimeout(bildirimSuresi);
  bildirimSuresi = setTimeout(() => $("bildirim").classList.remove("acik"), 2500);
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
  // Güven kutusu: cevabın ne kadar dayanağı var?
  if (s.dogrulanamayan.length || (s.bulundu && !s.kaynaklar.length))
    kutu.append(oge("p", { className: "not dikkat" }, oge("b", {}, "Bir bölümü doğrulanamadı. "), "Kullanmadan önce aşağıdaki maddeyi kendin oku."));
  else if (!s.bulundu)
    kutu.append(oge("p", { className: "not bilgi" }, oge("b", {}, "Belgelerde yok. "), "Ücret, takvim ve bölüme özel kurallar bu belgelerde yer almaz. Öğrenci İşleri'ne veya bölümüne sor."));
  else
    kutu.append(oge("p", { className: "not tamam" }, oge("b", {}, s.kaynaklar.length > 1 ? `${s.kaynaklar.length} alıntının tümü belgede bulundu. ` : "Alıntı belgede bulundu. "), "Yorum yapay zekâya aittir, karar vermeden maddeyi oku."));
  if (s.kaynaklar.length)
    kutu.append(oge("div", { className: "kartlar" }, ...s.kaynaklar.map((k) =>
      oge("button", { className: "kart", type: "button", onclick: () => kaynakAc(k) },
        oge("span", { className: "no" }, String(k.no)),
        oge("span", {}, k.baslik || "Giriş", oge("small", {}, `${k.belge}, sayfa ${k.sayfa}`))))));
  const kopya = oge("button", { className: "sade", type: "button" }, "Kopyala");
  kopya.onclick = async () => {
    const kaynak = s.kaynaklar.map((k) => `[${k.no}] ${k.belge}, ${k.baslik}, s.${k.sayfa}`).join("\n");
    try { await navigator.clipboard.writeText(`${s.cevap}\n\n${kaynak}`.trim()); bildir("Cevap ve kaynakları kopyalandı"); }
    catch { bildir("Kopyalanamadı, metni elle seç"); }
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
  devamCiz();
  menuCiz();
}
// Son cevabın altında tek dokunuşla sorulabilen devam soruları
function devamCiz() {
  document.querySelector(".devam")?.remove();
  if (acik?.mesajlar.at(-1)?.bulundu)
    $("mesajlar").append(oge("div", { className: "devam" }, ...DEVAM_SORULARI.map((d) => oge("button", { type: "button", onclick: () => sor(d) }, d))));
}
// Bekleme ekranı: üç gerçek adım. Sunucu bir adımı bitirince ne bulduğu altına yazılır.
function adimlarOgesi() {
  const satirlar = ADIMLAR.map((ad) => oge("li", {}, ad));
  satirlar[0].className = "aktif";
  const kutu = oge("ol", { className: "adimlar" }, ...satirlar);
  const yavas = setTimeout(() => kutu.append(oge("li", { className: "yavas" }, "Yapay zekâ servisi yoğun, biraz daha sürebilir.")), 12000);
  return { kutu, bitir: () => clearTimeout(yavas), ilerle({ no, bilgi }) {
    const li = satirlar[no - 1];
    li.className = "tamam";
    if (satirlar[no]) satirlar[no].className = "aktif";
    const metin = no === 1 ? bilgi : no === 2 ? bilgi.slice(0, 3).join(", ") + (bilgi.length > 3 ? ` ve ${bilgi.length - 3} madde daha` : "") : "";
    if (metin) li.append(oge("small", {}, metin));
    $("akis").scrollTop = $("akis").scrollHeight;
  } };
}
// Sohbetleri "Bugün / Son 7 gün / Daha eski" başlıkları altında gösterir
function tarihGrubu(tarih) {
  const bugun = new Date().setHours(0, 0, 0, 0);
  return tarih >= bugun ? "Bugün" : tarih >= bugun - 6 * 864e5 ? "Son 7 gün" : "Daha eski";
}
function menuCiz() {
  const ogeler = [];
  let grup = "";
  for (const s of sohbetler) {
    const g = tarihGrubu(s.tarih || 0);
    if (g !== grup) ogeler.push(oge("h2", {}, (grup = g)));
    ogeler.push(oge("div", { className: s === acik ? "secili" : "" },
      oge("button", { className: "sade", type: "button", title: s.ad, onclick: () => sohbetAc(s) }, s.ad),
      oge("button", { className: "sade", type: "button", ariaLabel: `${s.ad} sohbetini sil`, onclick: () => silSor(s) }, "Sil")));
  }
  if (!ogeler.length) ogeler.push(oge("h2", {}, "Sohbetlerin"), oge("p", {}, "Sorduğun sorular burada birikir. Yalnızca bu tarayıcıda saklanır."));
  $("sohbetler").replaceChildren(...ogeler);
}
function silSor(s) {
  if (bekliyor) return bildir("Önce bu cevabın bitmesini bekle");
  const kutu = $("silOnay");
  $("sAd").textContent = s.ad;
  kutu.returnValue = "";
  kutu.onclose = () => {
    if (kutu.returnValue !== "sil") return;
    sohbetler = sohbetler.filter((x) => x !== s);
    kaydet();
    if (s === acik) sohbetAc(null); else menuCiz();
    bildir("Sohbet silindi");
  };
  kutu.showModal();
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
    acik = { ad: soru.slice(0, 60), tarih: Date.now(), mesajlar: [] };
    sohbetler.unshift(acik);
    ciz();
  }
  document.querySelector(".devam")?.remove();
  const bekleme = adimlarOgesi(), durum = bekleme.kutu;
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
        if (tur === "adim") bekleme.ilerle(veri);
        if (tur === "hata") throw new Error(veri);
        if (tur === "sonuc") sonuc = veri;
      }
    }
    if (!sonuc) throw new Error("Bağlantı yarıda kesildi. Yeniden dene.");
    acik.mesajlar.push(sonuc);
    durum.replaceWith(cevapOgesi(sonuc));
    devamCiz();
    kaydet();
  } catch (hata) {
    const mesaj = hata instanceof TypeError ? "Sunucuya ulaşılamadı. Çalıştığından emin ol." : hata.message;
    durum.replaceWith(oge("p", { className: "uyari" }, mesaj, " ",
      oge("button", { className: "sade", type: "button", onclick: (e) => { if (bekliyor) return; const p = e.target.parentElement; p.previousElementSibling.remove(); p.remove(); sor(soru); } }, "Yeniden dene")));
  } finally {
    bekleme.bitir();
    bekliyor = false;
    $("gonder").disabled = false;
    menuCiz();
    $("soru").focus();
  }
}

// ---------- Düğmeler ----------
function simge(yol) {
  const NS = "http://www.w3.org/2000/svg", svg = document.createElementNS(NS, "svg"), p = document.createElementNS(NS, "path");
  svg.setAttribute("viewBox", "0 0 24 24"); svg.setAttribute("aria-hidden", "true"); p.setAttribute("d", yol);
  svg.append(p);
  return svg;
}
function konuSec(sira) {
  [...$("konular").children].forEach((d, i) => d.setAttribute("aria-pressed", i === sira));
  $("ornekler").replaceChildren(...KONULAR[sira][2].map((s) => oge("button", { type: "button", onclick: () => sor(s) }, s, oge("span", {}, "Sor"))));
}
$("konular").append(...KONULAR.map(([ad, yol], i) => oge("button", { type: "button", onclick: () => konuSec(i) }, simge(yol), ad)));
konuSec(0);

const KISISEL = /\b\d{11}\b|\b0?5\d{2}[ -]?\d{3}[ -]?\d{2}[ -]?\d{2}\b|\S+@\S+\.\S+/;
function gonder() {
  const soru = $("soru").value.trim();
  $("uyari").hidden = true;
  $("soru").value = "";
  $("soru").oninput({ target: $("soru") });
  sor(soru);
}
$("form").onsubmit = (e) => {
  e.preventDefault();
  const soru = $("soru").value.trim();
  if (bekliyor) return bildir("Önce bu cevabın bitmesini bekle");
  if (soru.length < 2) return bildir("Önce bir soru yaz");
  if (KISISEL.test(soru)) { $("uyari").hidden = false; $("uDuzenle").focus(); return; }
  gonder();
};
$("uDuzenle").onclick = () => { $("uyari").hidden = true; $("soru").focus(); };
$("uGonder").onclick = gonder;
$("soru").onkeydown = (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); $("form").requestSubmit(); }
};
$("soru").oninput = ({ target }) => {
  target.style.height = "auto";
  target.style.height = `${target.scrollHeight}px`;
  const kalan = target.maxLength - target.value.length;
  $("sayac").textContent = kalan <= 80 ? `${kalan} harf kaldı` : "";
};
addEventListener("offline", () => bildir("İnternet bağlantın kesildi"));
addEventListener("online", () => bildir("Bağlantı geri geldi"));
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
    ? uyan.map((b) => oge("li", {}, oge("a", { href: `/belge/${encodeURIComponent(b.dosya)}`, target: "_blank", rel: "noopener" }, b.belge, oge("small", {}, `${b.tur}, ${b.sayfa} sayfa, ${b.madde} madde`))))
    : [oge("li", {}, "Bu adla bir belge yok.")]));
}
async function belgeYukle() {
  const yanit = await fetch("/api/belgeler");
  if (!yanit.ok) throw new Error();
  belgeler = await yanit.json();
  const topla = (alan) => belgeler.reduce((t, b) => t + b[alan], 0);
  $("kapsam").textContent = `${belgeler.length} resmî belge, ${topla("sayfa")} sayfa, ${topla("madde")} madde taranır.`;
  $("belgeMenu").replaceChildren(...["Yönetmelik", "Yönerge"].map((tur) => {
    const l = belgeler.filter((b) => b.tur === tur);
    return oge("details", { open: tur === "Yönetmelik" }, oge("summary", {}, tur === "Yönerge" ? "Yönerge ve esaslar" : "Yönetmelikler", oge("span", {}, String(l.length))),
      ...l.map((b) => oge("a", { href: `/belge/${encodeURIComponent(b.dosya)}`, target: "_blank", rel: "noopener", title: `${b.belge}, ${b.sayfa} sayfa` }, b.belge)));
  }));
}
belgeYukle().catch(() => {});      // olmazsa liste açılınca yeniden denenir
$("belgeAc").onclick = async () => {
  $("belgeler").showModal();
  try { if (!belgeler.length) await belgeYukle(); belgeCiz(); }
  catch { $("bListe").replaceChildren(oge("li", {}, "Belge listesi alınamadı. Sunucunun açık olduğundan emin ol.")); }
};
$("bAra").oninput = belgeCiz;
$("bKapat").onclick = () => $("belgeler").close();
ciz();
