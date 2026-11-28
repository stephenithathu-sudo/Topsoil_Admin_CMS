-- =============================================================================
-- Topsoil Paving CMS — Supabase Row Level Security policies
-- =============================================================================
-- Paste this whole file into:  Supabase Dashboard → SQL Editor → New query → Run
--
-- Why:
--   The public website reads products and projects with the anon key, but RLS
--   was blocking those reads (empty catalogue/portfolio) and the contact form
--   insert. These policies define exactly what anonymous visitors may see.
--
-- Security model:
--   anon        → read active products, read projects. Nothing else.
--   service_role→ full access (bypasses RLS). Used only by the FastAPI backend
--                 for admin CRUD, enquiry writes, uploads and dashboard stats.
--
-- Note: the FastAPI app now performs public reads and enquiry inserts with the
--   service-role client (see topsoil_cms_new/routers), so it keeps working even
--   before these policies are applied. Applying them is still recommended:
--   they keep the anon key safely scoped if it is ever used directly.
-- =============================================================================

-- ── Enable RLS (idempotent) ──────────────────────────────────────────────────
alter table public.products  enable row level security;
alter table public.projects  enable row level security;
alter table public.enquiries enable row level security;

-- ── products: anonymous visitors see active products only ────────────────────
drop policy if exists "public read active products" on public.products;
create policy "public read active products"
  on public.products
  for select
  to anon, authenticated
  using (is_active = true);

-- ── projects: the whole portfolio is public ──────────────────────────────────
drop policy if exists "public read projects" on public.projects;
create policy "public read projects"
  on public.projects
  for select
  to anon, authenticated
  using (true);

-- ── enquiries: intentionally no anon policy ──────────────────────────────────
-- Enquiries contain customer contact details, so nobody with the anon key can
-- read OR write them directly. The FastAPI backend inserts them with the
-- service-role key (POST /api/enquiries) and only the admin JWT can list them.

-- =============================================================================
-- Verify after running (should show one SELECT policy for products and one for
-- projects, and none for enquiries):
--
--   select tablename, policyname, cmd, roles
--   from pg_policies
--   where schemaname = 'public'
--     and tablename in ('products', 'projects', 'enquiries')
--   order by tablename;
-- =============================================================================
