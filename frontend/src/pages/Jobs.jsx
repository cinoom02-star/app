import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, dt } from "../lib/api";
import { PageHeader, Section, StatusBadge, Empty } from "../components/kit";

export default function Jobs() {
  const [jobs, setJobs] = useState(null);
  useEffect(() => {
    const load = () => api.get("/jobs").then((r) => setJobs(r.data));
    load();
    const t = setInterval(load, 5000);
    return () => clearInterval(t);
  }, []);
  return (
    <div className="space-y-6">
      <PageHeader title="Görev Kuyruğu" sub="Veritabanı tabanlı kalıcı kuyruk. Sunucu yeniden başlasa da görevler kaldığı yerden devam eder." />
      <Section testId="jobs-list">
        {!jobs ? "Yükleniyor…" : jobs.length === 0 ? <Empty>Görev yok. AI Komut Merkezi'nden başlat.</Empty> : (
          <div className="divide-y">
            {jobs.map((j) => (
              <Link key={j.id} to={`/gorevler/${j.id}`} data-testid={`job-row-${j.id}`} className="flex flex-wrap items-center gap-4 py-3 transition-colors hover:bg-muted/40">
                <span className="font-mono text-sm text-muted-foreground">#{j.id}</span>
                <span className="min-w-0 flex-1 truncate text-sm">{j.command}</span>
                <span className="font-mono text-xs text-muted-foreground">{Object.values(j.counts).reduce((a, b) => a + b, 0)}/{j.total || "?"}</span>
                <StatusBadge status={j.status} />
                <span className="text-xs text-muted-foreground">{dt(j.created_at)}</span>
              </Link>
            ))}
          </div>
        )}
      </Section>
    </div>
  );
}
