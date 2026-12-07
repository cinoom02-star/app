import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { api, errMsg } from "../lib/api";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";

export default function Login() {
  const [setup, setSetup] = useState(null);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const nav = useNavigate();
  useEffect(() => {
    api.get("/auth/status").then((r) => setSetup(r.data.setup_required)).catch(() => setSetup(false));
  }, []);
  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      const r = await api.post(setup ? "/auth/setup" : "/auth/login", { email, password });
      localStorage.setItem("kzly_token", r.data.token);
      nav("/");
    } catch (err) {
      toast.error(errMsg(err));
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="grain grid min-h-screen bg-background lg:grid-cols-[1.1fr_1fr]">
      <div className="relative hidden flex-col justify-between overflow-hidden border-r bg-card p-12 lg:flex">
        <div className="font-display text-3xl font-extrabold"><span className="text-primary">KZLY</span> POD AI</div>
        <div className="rise">
          <h1 className="text-5xl font-extrabold leading-[1.05] lg:text-6xl">Tek Türkçe komut.<br /><span className="text-primary">Gerçek</span> ürünler.</h1>
          <p className="mt-6 max-w-md text-muted-foreground">Araştırma, tasarım, SEO, maliyet ve Printify taslakları — sahte veri yok, izinsiz harcama yok.</p>
        </div>
        <div className="font-mono text-xs text-muted-foreground">Hedef: ilk organik sipariş · 14.02.2027</div>
        <div className="pointer-events-none absolute -right-24 -top-24 h-96 w-96 rounded-full bg-primary/20 blur-3xl" />
      </div>
      <div className="flex items-center justify-center p-8">
        <form onSubmit={submit} className="rise w-full max-w-sm space-y-5" data-testid="login-form">
          <div>
            <h2 className="text-2xl font-bold">{setup ? "Yönetici hesabını oluştur" : "Giriş yap"}</h2>
            <p className="mt-1 text-sm text-muted-foreground">
              {setup ? "İlk kurulum: bu panel yalnızca sana özeldir. Parola bcrypt ile saklanır." : "KZLY POD AI yönetim paneli"}
            </p>
          </div>
          <Input data-testid="login-email-input" type="email" required placeholder="E-posta" value={email} onChange={(e) => setEmail(e.target.value)} />
          <Input data-testid="login-password-input" type="password" required minLength={8} placeholder="Parola (en az 8 karakter)" value={password} onChange={(e) => setPassword(e.target.value)} />
          <Button data-testid="login-submit-button" type="submit" className="w-full" disabled={busy || setup === null}>
            {busy ? "Bekleyin…" : setup ? "Hesabı oluştur" : "Giriş"}
          </Button>
        </form>
      </div>
    </div>
  );
}
