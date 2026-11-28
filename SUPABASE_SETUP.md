# Supabase Setup Guide — Topsoil_AdminCMS

Follow these steps exactly, in order.

---

## Step 1 — Create a Supabase Project

1. Go to https://supabase.com and sign in (free account)
2. Click **New Project**
3. Fill in:
   - **Name:** `topsoil-cms`
   - **Database Password:** Choose a strong password — SAVE IT, you'll need it
   - **Region:** Choose closest to Kenya (EU West or US East)
4. Click **Create new project** — wait ~2 minutes for provisioning

---

## Step 2 — Get Your API Keys

1. In your project: **Settings → API**
2. Copy the Project URL and API keys into your backend `.env`:

```env
SUPABASE_URL=https://xxxx.supabase.co
SUPABASE_ANON_KEY=your_anon_or_publishable_key
SUPABASE_SERVICE_KEY=your_service_role_or_secret_key
```

The anon/publishable key is used for public API requests. The service-role/
secret key is used only by the backend for admin operations. **Never expose
the service key in frontend code or commit it to Git.**

## Step 3 — Understand the Database Connection

The backend connects to Supabase through its client API using `SUPABASE_URL`
and the keys above. It does **not** use a PostgreSQL connection string, so
`DATABASE_URL` and the database password are not needed by this application.

The client is initialized when an API endpoint needs it. The server currently
does not check Supabase connectivity at startup. After creating the required
tables in Supabase, test the connection by calling `GET /api/products` from
the running API or opening `http://localhost:8000/docs` and trying that
endpoint. A successful response confirms the API can reach Supabase and read
the table.

---

## Step 4 — Create Storage Buckets

1. In your project sidebar: **Storage**
2. Click **New bucket** — create these two buckets:

   | Bucket name      | Public? |
   |------------------|---------|
   | `product-images` | ✅ YES  |
   | `project-images` | ✅ YES  |

   > **Why public?** Website visitors need to load product images directly in
   > their browser. Public buckets serve images via a CDN URL without auth.

3. For each bucket, set the **Access policy**:
   - Go to bucket → **Policies** tab
   - Add policy: **Allow SELECT for everyone (public read)**
   - Add policy: **Allow INSERT/UPDATE/DELETE for authenticated users only**

---

## Step 5 — Set Up Your .env File

```bash
# In your topsoil_cms folder:
Copy-Item .env.example .env   # Windows PowerShell
cp .env.example .env          # Mac/Linux
```

Open `.env` and fill in the Supabase values from Step 2 and the Cloudinary
values from your Cloudinary dashboard. Do not put these credentials in frontend
files.

Generate your password hash:
```bash
python -c "

from passlib.context import CryptContext
ctx = CryptContext(schemes=['bcrypt_sha256', 'bcrypt'])
print(ctx.hash('your_admin_password_here'))
"
```
Paste the output into `ADMIN_PASSWORD_HASH` in `.env`.

Generate your JWT secret:
```bash
openssl rand -hex 32
```
Paste into `JWT_SECRET` in `.env`.

---

## Step 6 — Install Dependencies & Run

Use Python 3.12 for this project. The pinned dependencies may not have
prebuilt wheels for newer Python releases, which can make `pip` try to build
`psycopg2-binary` or `pydantic-core` from source.

```bash
# From the topsoil_cms_new folder, create and activate a virtual environment
py -3.12 -m venv venv312
.\venv312\Scripts\Activate.ps1

# Install packages
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

# Start the API, website, and CMS together
python -m uvicorn main:app --reload --port 8000
```

On startup you should see:
```
Starting Topsoil Paving CMS v1.0.0
```

The API uses the Supabase client and does not test the database connection or
create database tables at startup. Create the `products`, `projects`, and
`enquiries` tables in Supabase before using the endpoints. Then test the
connection as described in Step 3.

---

## Step 7 — Test in Swagger UI

Open http://localhost:8000/docs

1. Find **POST /api/auth/login** → click **Try it out**
2. Enter your admin email and password → **Execute**
3. Copy the `access_token` from the response
4. Click **Authorize 🔒** at the top → enter `Bearer <your_token>`
5. Now test any endpoint

---

## Step 8 — Open the connected website and CMS

FastAPI serves the static website from the sibling
`topsoil-website\topsoil-website\public` folder, the CMS from `cms final.html`
at `/admin`, and its API at `/api`. Keep this folder layout intact. Start the
server from `topsoil_cms_new`, then open:

- Website: `http://localhost:8000/`
- CMS: `http://localhost:8000/admin`
- API health check: `http://localhost:8000/health`

The website's data adapter maps CMS product and project fields to the static
HTML templates. Its contact form submits enquiries to the API. If hosting the
website separately, set the public `TOPSOIL_API_BASE` before loading
`assets/js/api.js` and add the website's origin to `ALLOWED_ORIGINS`; do not
put backend credentials in website files.

In the CMS, product and project images can be browsed locally or dragged into
their forms. Projects can also have an optional raw video uploaded separately,
so adding a project image does not require adding a video. Images support JPEG,
PNG, WEBP, and GIF up to 10 MB; videos support MP4, WebM, and MOV up to 100 MB.
The CMS saves the product or project first, then uploads selected files to
Cloudinary through the authenticated API.

---

## Step 9 — View Your Data in Supabase

Once you start adding products via the API, you can see and edit the raw data:
1. Supabase Dashboard → **Table Editor**
2. Select `products`, `projects`, or `enquiries`
3. You can edit cells directly here as a quick-edit CMS

---

## Common Errors

| Error | Cause | Fix |
|-------|-------|-----|
| `Failed to build installable wheels` | Python version is newer than supported by a pinned package | Create and activate a Python 3.12 virtual environment, then install requirements again |
| Supabase request fails or cannot connect | Incorrect `SUPABASE_URL` or API key | Verify the Project URL and keys in Supabase **Settings → API**, then restart the backend |
| Table or relation not found | Required table has not been created, or its name is incorrect | Create the `products`, `projects`, and `enquiries` tables in Supabase |
| `Invalid token` or permission error from Supabase | Wrong key or table policies block the request | Check the anon key and RLS policies; keep the service-role key backend-only |
| `bucket not found` | Bucket name mismatch | Check the storage bucket name in the Supabase dashboard |
| `Unauthorized` on API | JWT expired or missing | Re-login to get a fresh token |

---

## Deploying to Production (Railway)

```bash
# 1. Push your code to GitHub (make sure .env is in .gitignore)
git init && git add . && git commit -m "initial"
git remote add origin https://github.com/yourname/topsoil-cms
git push -u origin main

# 2. Go to railway.app → New Project → Deploy from GitHub repo
# 3. Add all your .env variables in Railway → Variables tab
# 4. Railway auto-detects uvicorn and deploys — you get a public URL

# 5. Update ALLOWED_ORIGINS in .env (Railway) to include your frontend URL
```
