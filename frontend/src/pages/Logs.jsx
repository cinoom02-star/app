import { useEffect, useState } from "react";
import { toast } from "sonner";
import { api, dt, errMsg } from "../lib/api";
import { PageHeader, Section } from "../components/kit";
import { Button } from "../components/ui/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "../components/ui/tabs";

export default function Logs() {
  const [d, setD] = useState(null);
  useEffect(() => { api.get("/logs").then((r) => setD(r.data)); }, []);
  const backup = () => api.post("/system/backup").then((r) => toast.success(`Yedek: ${r.data.file}`)).catch((e) => toast.error(errMsg(e)));
  return (
    <div>
      <PageHeader title="Sistem Logları" sub="Denetim kayıtları ve ajan çağrıları. Gizli anahtarlar loglanmaz.">
        <Button variant="outline" onClick={backup} data-testid="backup-btn">Veritabanı yedeği al</Button>
      </PageHeader>
      <Section testId="logs-section">
        <Tabs defaultValue="audit">
          <TabsList><TabsTrigger value="audit" data-testid="logs-tab-audit">Denetim</TabsTrigger><TabsTrigger value="agents" data-testid="logs-tab-agents">Ajan çağrıları</TabsTrigger></TabsList>
          <TabsContent value="audit">
            <div className="divide-y text-xs">{d?.audit.map((a) => (
              <div key={a.id} className="flex gap-3 py-1.5"><span className="w-36 shrink-0 text-muted-foreground">{dt(a.at)}</span>
                <span className={`w-12 shrink-0 font-mono ${a.level === "error" ? "text-destructive" : a.level === "warn" ? "text-[hsl(var(--warn))]" : ""}`}>{a.level}</span>
                <span className="w-40 shrink-0 font-mono">{a.action}</span><span className="min-w-0 break-words">{a.detail}</span></div>
            ))}</div>
          </TabsContent>
          <TabsContent value="agents">
            <div className="divide-y text-xs">{d?.agent_runs.map((a) => (
              <div key={a.id} className="flex gap-3 py-1.5"><span className="w-36 shrink-0 text-muted-foreground">{dt(a.at)}</span>
                <span className="w-24 shrink-0 font-mono">{a.agent}</span><span className="w-40 shrink-0 truncate font-mono">{a.provider}/{a.model}</span>
                <span className="w-16 shrink-0 font-mono">{a.ms}ms</span><span className={a.ok ? "" : "text-destructive"}>{a.action}{a.error ? ` — ${a.error}` : ""}</span></div>
            ))}</div>
          </TabsContent>
        </Tabs>
      </Section>
    </div>
  );
}
