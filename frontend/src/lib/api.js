import axios from "axios";

export const BASE = `${process.env.REACT_APP_BACKEND_URL}/api`;
export const api = axios.create({ baseURL: BASE });

api.interceptors.request.use((cfg) => {
  const t = localStorage.getItem("kzly_token");
  if (t) cfg.headers.Authorization = `Bearer ${t}`;
  return cfg;
});

api.interceptors.response.use(
  (r) => r,
  (err) => {
    if (err.response?.status === 401 && !err.config.url.startsWith("/auth/")) {
      localStorage.removeItem("kzly_token");
      window.location.href = "/giris";
    }
    return Promise.reject(err);
  },
);

export const errMsg = (e) => {
  const d = e?.response?.data?.detail;
  if (typeof d === "string") return d;
  if (Array.isArray(d)) return d.map((x) => x.msg).join(", ");
  return e?.message || "Bilinmeyen hata";
};

export const fileUrl = (itemId, name) =>
  `${BASE}/files/${itemId}/${name}?t=${encodeURIComponent(localStorage.getItem("kzly_token") || "")}`;

export const STATUS = {
  pending: "Bekliyor",
  planning: "Araştırılıyor",
  designing: "Tasarım oluşturuluyor",
  seo: "SEO hazırlanıyor",
  qc: "Kalite kontrolünde",
  pricing: "Fiyat kontrolünde",
  uploading: "Printify'a yükleniyor",
  awaiting_mockup: "Mockup bekleniyor",
  awaiting_approval: "Yayın onayı bekliyor",
  publishing: "Yayınlanıyor",
  published: "Yayınlandı",
  error: "Hata",
  paused: "Duraklatıldı",
  cancelled: "İptal edildi",
  running: "Çalışıyor",
  completed: "Tamamlandı",
  items: "Ürünler işleniyor",
};

export const fmt = (v, suffix = "") => (v === null || v === undefined ? null : `${v}${suffix}`);
export const dt = (s) => (s ? new Date(s).toLocaleString("tr-TR") : "—");
