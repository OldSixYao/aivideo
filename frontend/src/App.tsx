import {
  Activity, Boxes, CheckCircle2, ChevronRight, CircleAlert, Clapperboard, Database,
  FileSpreadsheet, HardDrive, ImagePlus, Layers3, ListChecks, LoaderCircle, PackagePlus,
  Pause, Play, Plus, RefreshCw, Upload, XCircle,
} from "lucide-react";
import { FormEvent, ReactNode, useEffect, useState } from "react";

type View = "dashboard" | "products" | "jobs" | "batches";
type Health = { status: string; components?: Record<string, string>; disk_free_bytes?: number };
type Costs = { total_cost: number | string; currency: string };
type Product = { id: string; sku: string; name: string; category: string; selling_points: string[]; color_name: string | null; material: string | null; price: number | string | null; currency: string; status: string; created_at: string };
type Job = { id: string; product_id: string; batch_id: string | null; status: string; current_stage: string | null; retry_count: number; estimated_cost: number | string | null; actual_cost: number | string | null; error_code: string | null; error_message: string | null; created_at: string };
type Batch = { id: string; name: string; status: string; created_at: string; summary: { total_jobs: number; by_status: Record<string, number>; estimated_cost: number | string; actual_cost: number | string } };
type ImportResult = { status: string; total_rows: number; created: { row: number; sku: string; product_id: string; asset_id: string }[]; errors: { row: number; sku: string; errors: string[] }[] };

const navItems: { id: View; label: string; icon: typeof Activity }[] = [
  { id: "dashboard", label: "仪表盘", icon: Activity },
  { id: "products", label: "商品", icon: Boxes },
  { id: "jobs", label: "任务", icon: Clapperboard },
  { id: "batches", label: "批次", icon: Layers3 },
];

const statusText: Record<string, string> = {
  CREATED: "未开始", PREPROCESSING: "图片处理中", IMAGE_QUEUED: "图片排队中", IMAGE_GENERATING: "图片生成中",
  IMAGE_REVIEW: "待审核图片", STORYBOARD_READY: "分镜已生成", VIDEO_QUEUED: "视频排队中", VIDEO_GENERATING: "视频生成中",
  ASSEMBLING: "成片合成中", FINAL_REVIEW: "待审核成片", RETRY_WAIT: "等待重试", COMPLETED: "已完成",
  REJECTED: "已拒绝", FAILED: "失败", CANCELLED: "已取消", DRAFT: "待上传图片", READY: "可创建任务", RUNNING: "运行中", PAUSED: "已暂停",
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, init);
  if (!response.ok) {
    let message = `请求失败 (${response.status})`;
    try {
      const payload = (await response.json()) as { detail?: string };
      if (payload.detail) message = payload.detail;
    } catch {
      // A proxy or web server may return a non-JSON error response.
    }
    throw new Error(message);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

function formatMoney(value: number | string | null | undefined, currency = "USD") {
  return new Intl.NumberFormat("en-US", { style: "currency", currency, minimumFractionDigits: 2 }).format(Number(value ?? 0));
}
function formatDate(value: string) { return new Intl.DateTimeFormat("zh-CN", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" }).format(new Date(value)); }
function formatBytes(value?: number) { return value ? `${(value / 1024 ** 3).toFixed(1)} GB` : "--"; }
function statusClass(status: string) {
  if (["COMPLETED", "READY", "RUNNING", "ok"].includes(status)) return "success";
  if (["FAILED", "REJECTED", "CANCELLED"].includes(status)) return "danger";
  if (["DRAFT", "PAUSED", "RETRY_WAIT", "degraded"].includes(status)) return "warning";
  return "neutral";
}
function StatusPill({ status }: { status: string }) { return <span className={`status-pill ${statusClass(status)}`}>{statusText[status] ?? status}</span>; }
function EmptyState({ icon, title, children }: { icon: ReactNode; title: string; children?: ReactNode }) { return <div className="empty-state">{icon}<p>{title}</p>{children && <span>{children}</span>}</div>; }

function App() {
  const [view, setView] = useState<View>("dashboard");
  const [health, setHealth] = useState<Health>({ status: "检查中" });
  const [costs, setCosts] = useState<Costs>({ total_cost: 0, currency: "USD" });
  const [products, setProducts] = useState<Product[]>([]);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [batches, setBatches] = useState<Batch[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);
  const [notice, setNotice] = useState<{ kind: "success" | "error"; text: string } | null>(null);

  const loadData = async () => {
    setLoading(true);
    const [healthResult, costResult, productResult, jobResult, batchResult] = await Promise.allSettled([
      request<Health>("/api/v1/system/health"), request<Costs>("/api/v1/system/costs"), request<Product[]>("/api/v1/products"), request<Job[]>("/api/v1/jobs"), request<Batch[]>("/api/v1/batches"),
    ]);
    if (healthResult.status === "fulfilled") setHealth(healthResult.value); else setHealth({ status: "离线" });
    if (costResult.status === "fulfilled") setCosts(costResult.value);
    if (productResult.status === "fulfilled") setProducts(productResult.value);
    if (jobResult.status === "fulfilled") setJobs(jobResult.value);
    if (batchResult.status === "fulfilled") setBatches(batchResult.value);
    if ([costResult, productResult, jobResult, batchResult].some((result) => result.status === "rejected")) setNotice({ kind: "error", text: "部分本地数据无法加载，请确认服务已启动。" });
    setLoading(false);
  };

  useEffect(() => { void loadData(); }, []);

  const run = async (key: string, action: () => Promise<string | void>) => {
    setBusy(key); setNotice(null);
    try {
      const message = await action();
      await loadData();
      if (message) setNotice({ kind: "success", text: message });
    } catch (error) {
      setNotice({ kind: "error", text: error instanceof Error ? error.message : "操作失败" });
    } finally { setBusy(null); }
  };

  const productById = new Map(products.map((product) => [product.id, product]));
  const activeJobs = jobs.filter((job) => !["COMPLETED", "REJECTED", "FAILED", "CANCELLED"].includes(job.status));
  const reviewJobs = jobs.filter((job) => ["IMAGE_REVIEW", "FINAL_REVIEW"].includes(job.status));
  const sectionLabel = navItems.find((item) => item.id === view)?.label;

  return <div className="app-shell">
    <aside className="sidebar">
      <div className="brand-mark"><Clapperboard size={19} /><span>FVS</span></div><div className="workspace-name">Fashion Video Studio</div>
      <nav aria-label="主导航">{navItems.map(({ id, label, icon: Icon }) => <button className={view === id ? "nav-item active" : "nav-item"} onClick={() => setView(id)} key={id} aria-label={label} title={label}><Icon size={17} /><span>{label}</span></button>)}</nav>
      <div className="sidebar-foot"><Database size={15} /><span>本地工作区</span></div>
    </aside>
    <main className="main-content">
      <header className="topbar"><div><p className="eyebrow">工作台 / {sectionLabel}</p><h1>{view === "dashboard" ? "内容生产概览" : sectionLabel}</h1></div><div className="topbar-actions"><button className="icon-button" title="刷新本地数据" aria-label="刷新本地数据" onClick={() => void loadData()} disabled={loading || Boolean(busy)}><RefreshCw size={16} className={loading ? "spin" : ""} /></button><div className="system-status"><span className={`status-dot ${health.status === "ok" ? "good" : ""}`} />系统 {health.status}</div></div></header>
      {notice && <div className={`notice ${notice.kind}`} role="status"><span>{notice.kind === "success" ? <CheckCircle2 size={17} /> : <CircleAlert size={17} />}</span>{notice.text}<button onClick={() => setNotice(null)} aria-label="关闭提示"><XCircle size={16} /></button></div>}
      {view === "dashboard" && <Dashboard health={health} costs={costs} jobs={jobs} activeJobs={activeJobs} reviewJobs={reviewJobs} productById={productById} onNavigate={setView} />}
      {view === "products" && <ProductsView products={products} busy={busy} run={run} />}
      {view === "jobs" && <JobsView products={products} jobs={jobs} productById={productById} busy={busy} run={run} />}
      {view === "batches" && <BatchesView batches={batches} jobs={jobs} productById={productById} busy={busy} run={run} />}
    </main>
  </div>;
}

function Dashboard({ health, costs, jobs, activeJobs, reviewJobs, productById, onNavigate }: { health: Health; costs: Costs; jobs: Job[]; activeJobs: Job[]; reviewJobs: Job[]; productById: Map<string, Product>; onNavigate: (view: View) => void }) {
  return <>
    <section className="metric-grid" aria-label="关键指标"><article className="metric"><span>进行中的任务</span><strong>{activeJobs.length}</strong><small>{jobs.length ? `共 ${jobs.length} 个工作流` : "当前没有工作流"}</small></article><article className="metric"><span>待审核素材</span><strong>{reviewJobs.length}</strong><small>图片与成片审核</small></article><article className="metric"><span>累计费用</span><strong>{formatMoney(costs.total_cost, costs.currency)}</strong><small>本地费用账本</small></article><article className="metric"><span>磁盘空间</span><strong>{formatBytes(health.disk_free_bytes)}</strong><small>素材与输出目录</small></article></section>
    <section className="overview-grid"><article className="panel queue-panel"><div className="panel-heading"><div><p className="eyebrow">生产队列</p><h2>最近任务</h2></div><button className="text-action" onClick={() => onNavigate("jobs")}>全部任务 <ChevronRight size={15} /></button></div>{jobs.length === 0 ? <EmptyState icon={<Clapperboard size={27} />} title="还没有内容任务">先在商品页创建商品并上传白底图</EmptyState> : <div className="table-wrap"><table><thead><tr><th>商品</th><th>状态</th><th>阶段</th><th>创建时间</th></tr></thead><tbody>{jobs.slice(0, 6).map((job) => <tr key={job.id}><td><b>{productById.get(job.product_id)?.name ?? "未知商品"}</b><span>{productById.get(job.product_id)?.sku ?? job.product_id.slice(0, 8)}</span></td><td><StatusPill status={job.status} /></td><td>{job.current_stage ?? "--"}</td><td>{formatDate(job.created_at)}</td></tr>)}</tbody></table></div>}</article><article className="panel components-panel"><div className="panel-heading"><div><p className="eyebrow">服务状态</p><h2>运行组件</h2></div><HardDrive size={18} className="muted-icon" /></div><div className="component-list">{Object.entries(health.components ?? { api: health.status }).map(([name, value]) => <div className="component-row" key={name}><span>{name}</span><b className={value === "ok" ? "healthy" : "warning"}>{value}</b></div>)}</div></article></section>
  </>;
}

function ProductsView({ products, busy, run }: { products: Product[]; busy: string | null; run: (key: string, action: () => Promise<string | void>) => Promise<void> }) {
  const [showForm, setShowForm] = useState(products.length === 0);
  const [showImport, setShowImport] = useState(false);
  const [form, setForm] = useState({ sku: "", name: "", category: "", sellingPoints: "", colorName: "", material: "", price: "", currency: "USD" });
  const [image, setImage] = useState<File | null>(null);
  const [csvFile, setCsvFile] = useState<File | null>(null);
  const [importResult, setImportResult] = useState<ImportResult | null>(null);
  const checkImage = (file: File | null) => { if (!file) throw new Error("请选择一张正面白底图"); if (file.size > 20 * 1024 * 1024) throw new Error("图片不能超过 20 MB"); };
  const createProduct = async (event: FormEvent) => {
    event.preventDefault();
    await run("product-create", async () => {
      const sellingPoints = form.sellingPoints.split(/[\r\n,，]/).map((value) => value.trim()).filter(Boolean);
      checkImage(image); if (!sellingPoints.length) throw new Error("请至少填写一个真实卖点");
      const product = await request<Product>("/api/v1/products", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ sku: form.sku, name: form.name, category: form.category, selling_points: sellingPoints, color_name: form.colorName || null, material: form.material || null, price: form.price || null, currency: form.currency }) });
      const data = new FormData(); data.append("file", image as File);
      await request(`/api/v1/products/${product.id}/garment-image`, { method: "POST", body: data });
      setForm({ sku: "", name: "", category: "", sellingPoints: "", colorName: "", material: "", price: "", currency: "USD" }); setImage(null); setShowForm(false); return "商品和白底图已保存";
    });
  };
  const uploadImage = async (product: Product, file: File | null) => {
    await run(`upload-${product.id}`, async () => { checkImage(file); const data = new FormData(); data.append("file", file as File); await request(`/api/v1/products/${product.id}/garment-image`, { method: "POST", body: data }); return `${product.name} 的白底图已保存`; });
  };
  const importCsv = async (event: FormEvent) => {
    event.preventDefault();
    await run("csv-import", async () => { if (!csvFile) throw new Error("请选择 UTF-8 CSV 文件"); const data = new FormData(); data.append("file", csvFile); const result = await request<ImportResult>("/api/v1/products/import", { method: "POST", body: data }); setImportResult(result); return result.status === "ok" ? `已导入 ${result.created.length} 个商品` : `已导入 ${result.created.length} 个商品，${result.errors.length} 行需要处理`; });
  };
  return <div className="workspace-stack">
    <section className="workspace-heading"><div><p className="eyebrow">商品库</p><h2>商品与白底图</h2></div><div className="heading-actions"><button className="secondary-action" onClick={() => setShowImport(!showImport)}><FileSpreadsheet size={16} />CSV 导入</button><button className="primary-action" onClick={() => setShowForm(!showForm)}><PackagePlus size={16} />新建商品</button></div></section>
    {showForm && <form className="panel form-panel" onSubmit={(event) => void createProduct(event)}><div className="panel-heading"><div><p className="eyebrow">新建商品</p><h2>商品事实</h2></div></div><div className="form-grid"><Field label="SKU" required><input value={form.sku} onChange={(event) => setForm({ ...form, sku: event.target.value })} maxLength={100} required /></Field><Field label="商品名称" required><input value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} maxLength={200} required /></Field><Field label="类别" required><input value={form.category} onChange={(event) => setForm({ ...form, category: event.target.value })} maxLength={100} required /></Field><Field label="主色"><input value={form.colorName} onChange={(event) => setForm({ ...form, colorName: event.target.value })} maxLength={100} /></Field><Field label="材质"><input value={form.material} onChange={(event) => setForm({ ...form, material: event.target.value })} maxLength={200} /></Field><Field label="价格"><input type="number" min="0" step="0.01" value={form.price} onChange={(event) => setForm({ ...form, price: event.target.value })} /></Field><Field label="币种"><input value={form.currency} onChange={(event) => setForm({ ...form, currency: event.target.value.toUpperCase() })} maxLength={3} required /></Field><Field label="真实卖点" required><textarea value={form.sellingPoints} onChange={(event) => setForm({ ...form, sellingPoints: event.target.value })} placeholder="每行一个卖点" required /></Field></div><div className="upload-row"><div><b>正面白底图</b><span>JPG、PNG 或 WebP，最大 20 MB。每个商品仅可关联一张图片。</span></div><label className="file-button"><ImagePlus size={16} />{image ? image.name : "选择图片"}<input type="file" accept="image/jpeg,image/png,image/webp" onChange={(event) => setImage(event.target.files?.[0] ?? null)} /></label></div><div className="form-actions"><button type="button" className="secondary-action" onClick={() => setShowForm(false)}>取消</button><button type="submit" className="primary-action" disabled={busy === "product-create"}>{busy === "product-create" ? <LoaderCircle className="spin" size={16} /> : <CheckCircle2 size={16} />}保存商品</button></div></form>}
    {showImport && <section className="panel import-panel"><div className="panel-heading"><div><p className="eyebrow">批量导入</p><h2>CSV 文件</h2></div></div><form className="inline-form" onSubmit={(event) => void importCsv(event)}><label className="file-button"><Upload size={16} />{csvFile ? csvFile.name : "选择 CSV"}<input type="file" accept=".csv,text/csv" onChange={(event) => setCsvFile(event.target.files?.[0] ?? null)} /></label><button className="primary-action" type="submit" disabled={busy === "csv-import"}>{busy === "csv-import" ? <LoaderCircle className="spin" size={16} /> : <Upload size={16} />}导入</button></form>{importResult && <ImportReport result={importResult} />}</section>}
    <section className="panel table-panel"><div className="panel-heading"><div><p className="eyebrow">商品库</p><h2>{products.length} 个商品</h2></div></div>{products.length === 0 ? <EmptyState icon={<Boxes size={27} />} title="还没有商品">新建商品或导入 CSV</EmptyState> : <div className="table-wrap"><table><thead><tr><th>商品</th><th>卖点</th><th>图片状态</th><th>价格</th><th>操作</th></tr></thead><tbody>{products.map((product) => <tr key={product.id}><td><b>{product.name}</b><span>{product.sku} · {product.category}</span></td><td className="points-cell">{product.selling_points.slice(0, 2).join(" · ")}</td><td><StatusPill status={product.status} /></td><td>{product.price ? formatMoney(product.price, product.currency) : "--"}</td><td>{product.status === "DRAFT" ? <label className="small-action"><Upload size={14} />上传图片<input type="file" accept="image/jpeg,image/png,image/webp" onChange={(event) => void uploadImage(product, event.target.files?.[0] ?? null)} disabled={busy === `upload-${product.id}`} /></label> : <span className="subtle-text">单图已锁定</span>}</td></tr>)}</tbody></table></div>}</section>
  </div>;
}

function JobsView({ products, jobs, productById, busy, run }: { products: Product[]; jobs: Job[]; productById: Map<string, Product>; busy: string | null; run: (key: string, action: () => Promise<string | void>) => Promise<void> }) {
  const readyProducts = products.filter((product) => product.status === "READY");
  const [productId, setProductId] = useState(readyProducts[0]?.id ?? ""); const [estimatedCost, setEstimatedCost] = useState("");
  useEffect(() => { if (!productId && readyProducts[0]) setProductId(readyProducts[0].id); }, [productId, readyProducts]);
  const createJob = async (event: FormEvent) => { event.preventDefault(); await run("job-create", async () => { if (!productId) throw new Error("请选择已上传白底图的商品"); await request<Job>("/api/v1/jobs", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ product_id: productId, estimated_cost: estimatedCost || null }) }); setEstimatedCost(""); return "任务已创建"; }); };
  const startJob = (job: Job) => run(`start-${job.id}`, async () => { await request<Job>(`/api/v1/jobs/${job.id}/start`, { method: "POST" }); return "任务已开始"; });
  return <div className="workspace-stack"><section className="workspace-heading"><div><p className="eyebrow">工作流</p><h2>内容任务</h2></div></section><form className="panel compact-form" onSubmit={(event) => void createJob(event)}><div className="form-inline-title"><Clapperboard size={18} /><div><b>创建任务</b><span>仅显示已有正面白底图的商品</span></div></div><select value={productId} onChange={(event) => setProductId(event.target.value)} disabled={!readyProducts.length}><option value="">选择商品</option>{readyProducts.map((product) => <option value={product.id} key={product.id}>{product.sku} · {product.name}</option>)}</select><input aria-label="预计费用" type="number" min="0" step="0.01" placeholder="预计费用（可选）" value={estimatedCost} onChange={(event) => setEstimatedCost(event.target.value)} /><button className="primary-action" type="submit" disabled={!readyProducts.length || busy === "job-create"}>{busy === "job-create" ? <LoaderCircle className="spin" size={16} /> : <Plus size={16} />}创建</button></form><section className="panel table-panel"><div className="panel-heading"><div><p className="eyebrow">任务列表</p><h2>{jobs.length} 个工作流</h2></div></div>{jobs.length === 0 ? <EmptyState icon={<ListChecks size={27} />} title="还没有任务">从已准备的商品创建第一个任务</EmptyState> : <div className="table-wrap"><table><thead><tr><th>商品</th><th>状态</th><th>当前阶段</th><th>预算</th><th>操作</th></tr></thead><tbody>{jobs.map((job) => <tr key={job.id}><td><b>{productById.get(job.product_id)?.name ?? "未知商品"}</b><span>{productById.get(job.product_id)?.sku ?? job.product_id.slice(0, 8)}</span></td><td><StatusPill status={job.status} /></td><td>{job.current_stage ?? "--"}</td><td>{formatMoney(job.estimated_cost)}</td><td>{job.status === "CREATED" ? <button className="small-action button-action" onClick={() => void startJob(job)} disabled={busy === `start-${job.id}`}><Play size={14} />开始</button> : <span className="subtle-text">{job.retry_count ? `已重试 ${job.retry_count} 次` : "--"}</span>}</td></tr>)}</tbody></table></div>}</section></div>;
}

function BatchesView({ batches, jobs, productById, busy, run }: { batches: Batch[]; jobs: Job[]; productById: Map<string, Product>; busy: string | null; run: (key: string, action: () => Promise<string | void>) => Promise<void> }) {
  const candidates = jobs.filter((job) => !job.batch_id); const [name, setName] = useState(""); const [selected, setSelected] = useState<string[]>([]);
  const toggle = (jobId: string) => setSelected((current) => current.includes(jobId) ? current.filter((id) => id !== jobId) : [...current, jobId]);
  const createBatch = async (event: FormEvent) => { event.preventDefault(); await run("batch-create", async () => { if (!name.trim()) throw new Error("请输入批次名称"); if (!selected.length) throw new Error("至少选择一个任务"); await request<Batch>("/api/v1/batches", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name, job_ids: selected }) }); setName(""); setSelected([]); return "批次已创建"; }); };
  const changeBatch = (batch: Batch, action: "start" | "pause" | "resume" | "cancel") => run(`batch-${action}-${batch.id}`, async () => { await request<Batch>(`/api/v1/batches/${batch.id}/${action}`, { method: "POST" }); return `批次已${action === "start" ? "启动" : action === "pause" ? "暂停" : action === "resume" ? "恢复" : "取消"}`; });
  return <div className="workspace-stack"><section className="workspace-heading"><div><p className="eyebrow">批量生产</p><h2>批次管理</h2></div></section><form className="panel batch-builder" onSubmit={(event) => void createBatch(event)}><div className="panel-heading"><div><p className="eyebrow">新建批次</p><h2>选择未归属任务</h2></div><span className="selection-count">已选 {selected.length}</span></div><div className="batch-controls"><input value={name} onChange={(event) => setName(event.target.value)} placeholder="批次名称" maxLength={200} /><button className="primary-action" type="submit" disabled={!candidates.length || busy === "batch-create"}>{busy === "batch-create" ? <LoaderCircle className="spin" size={16} /> : <Plus size={16} />}创建批次</button></div>{candidates.length === 0 ? <EmptyState icon={<Layers3 size={24} />} title="没有可加入批次的任务" /> : <div className="job-picker">{candidates.map((job) => <label className="job-option" key={job.id}><input type="checkbox" checked={selected.includes(job.id)} onChange={() => toggle(job.id)} /><span><b>{productById.get(job.product_id)?.name ?? "未知商品"}</b><small>{productById.get(job.product_id)?.sku ?? job.id.slice(0, 8)}</small></span><StatusPill status={job.status} /></label>)}</div>}</form><section className="batch-list">{batches.length === 0 ? <section className="panel"><EmptyState icon={<Layers3 size={27} />} title="还没有批次">选择任务后创建批次</EmptyState></section> : batches.map((batch) => <article className="panel batch-card" key={batch.id}><div className="panel-heading"><div><p className="eyebrow">{formatDate(batch.created_at)}</p><h2>{batch.name}</h2></div><StatusPill status={batch.status} /></div><div className="batch-stats"><div><span>任务</span><b>{batch.summary.total_jobs}</b></div><div><span>预计费用</span><b>{formatMoney(batch.summary.estimated_cost)}</b></div><div><span>实际费用</span><b>{formatMoney(batch.summary.actual_cost)}</b></div><div><span>进度</span><b>{Object.entries(batch.summary.by_status).map(([status, count]) => `${statusText[status] ?? status} ${count}`).join(" · ") || "--"}</b></div></div><div className="batch-actions">{batch.status === "CREATED" && <button className="small-action button-action" onClick={() => void changeBatch(batch, "start")} disabled={busy === `batch-start-${batch.id}`}><Play size={14} />启动</button>}{batch.status === "RUNNING" && <button className="small-action button-action" onClick={() => void changeBatch(batch, "pause")} disabled={busy === `batch-pause-${batch.id}`}><Pause size={14} />暂停</button>}{batch.status === "PAUSED" && <button className="small-action button-action" onClick={() => void changeBatch(batch, "resume")} disabled={busy === `batch-resume-${batch.id}`}><Play size={14} />恢复</button>}{["CREATED", "RUNNING", "PAUSED"].includes(batch.status) && <button className="small-action danger-action button-action" onClick={() => void changeBatch(batch, "cancel")} disabled={busy === `batch-cancel-${batch.id}`}><XCircle size={14} />取消</button>}</div></article>)}</section></div>;
}

function Field({ label, required, children }: { label: string; required?: boolean; children: ReactNode }) { return <label className="field"><span>{label}{required && <i>*</i>}</span>{children}</label>; }
function ImportReport({ result }: { result: ImportResult }) { return <div className="import-report"><div><b>{result.created.length}</b><span>已导入</span></div><div><b>{result.errors.length}</b><span>需处理</span></div>{result.errors.length > 0 && <ul>{result.errors.slice(0, 5).map((entry) => <li key={`${entry.row}-${entry.sku}`}>第 {entry.row} 行{entry.sku ? `（${entry.sku}）` : ""}：{entry.errors.join("；")}</li>)}</ul>}</div>; }

export default App;
