import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
from supabase import create_client
from datetime import date
from io import BytesIO
from sklearn.linear_model import LinearRegression

st.set_page_config(page_title="XENOVA | Xenon Monitoring", page_icon="🔆", layout="wide")
st.markdown("""
<style>
:root{--x-navy:#123B63;--x-blue:#1769AA;--x-cyan:#39B9D6;--x-ink:#243447;--x-muted:#64748B;--x-border:#E5EAF1}
.stApp{background:#F7F9FC;color:var(--x-ink)}
.xbrand{font-size:2rem;font-weight:850;letter-spacing:2.5px;color:var(--x-blue);line-height:1.1}
.xsub{font-size:.72rem;letter-spacing:1.6px;color:var(--x-muted);margin-top:7px}
.x-logo{display:block;margin:0 auto 10px;width:76px;height:76px}
.x-login-card{max-width:500px;margin:5vh auto 1.2rem;background:#fff;padding:28px 30px 24px;border:1px solid var(--x-border);border-radius:20px;text-align:center;box-shadow:0 12px 34px rgba(18,59,99,.06)}
.x-login-card .xbrand{font-size:2.15rem}
.x-login-card .x-tagline{color:var(--x-muted);font-size:.94rem;margin:12px 0 0}
div[data-testid="stForm"]{max-width:500px;margin:0 auto 2rem;padding:22px 26px 18px;background:#fff;border:1px solid var(--x-border);border-radius:16px;box-shadow:0 8px 24px rgba(18,59,99,.04)}
div[data-testid="stForm"] label{color:#334155;font-weight:600}
div[data-testid="stForm"] input{border-radius:9px;border-color:#D7E0EA}
div[data-testid="stForm"] button[kind="primaryFormSubmit"],div[data-testid="stForm"] button{background:var(--x-navy);border:1px solid var(--x-navy);color:#fff;border-radius:9px;font-weight:700;min-height:44px}
div[data-testid="stForm"] button:hover{background:var(--x-blue);border-color:var(--x-blue);color:#fff}
[data-testid="stSidebar"]{background:white;border-right:1px solid var(--x-border)}
[data-testid="stSidebar"] .xbrand{font-size:1.55rem}
[data-testid="stSidebar"] .x-logo{width:54px;height:54px;margin-bottom:7px}
.block-container{padding-top:1.4rem}
.normal{background:#E8F7EF;color:#137A45;padding:10px;border-radius:9px}
.warning{background:#FFF4D8;color:#8A5A00;padding:10px;border-radius:9px}
.critical{background:#FCE9DF;color:#A84316;padding:10px;border-radius:9px}
.limit{background:#FDE8E8;color:#B42318;padding:10px;border-radius:9px}
@media(max-width:700px){.x-login-card{margin:2vh 0 1rem;padding:24px 18px}div[data-testid="stForm"]{padding:18px;margin-bottom:1rem}}
</style>
""", unsafe_allow_html=True)

# Inline XENOVA mark: xenon bulb, filament, and light rays. No external image dependency.
XENOVA_LOGO = """<svg class="x-logo" viewBox="0 0 100 100" role="img" aria-label="XENOVA xenon lamp logo" xmlns="http://www.w3.org/2000/svg">
<defs>
  <linearGradient id="xglass" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#E8FAFF"/><stop offset="1" stop-color="#8ADCF0"/></linearGradient>
  <linearGradient id="xbase" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#123B63"/><stop offset="1" stop-color="#258BC0"/></linearGradient>
</defs>
<g fill="none" stroke-linecap="round" stroke-linejoin="round">
  <path d="M50 4v9M17 18l7 7M83 18l-7 7M8 48h10M82 48h10" stroke="#39B9D6" stroke-width="4"/>
  <path d="M50 17c-17 0-29 12-29 29 0 12 6 19 14 27 3 3 4 7 4 11h22c0-4 1-8 4-11 8-8 14-15 14-27 0-17-12-29-29-29Z" fill="url(#xglass)" stroke="#1769AA" stroke-width="3.5"/>
  <path d="M40 53c4-8 7-12 10-12s6 4 10 12M43 56h14M43 64h14" stroke="#123B63" stroke-width="3.5"/>
  <path d="M39 75h22v7H39zM41 84h18v5H41zM44 92h12" stroke="url(#xbase)" stroke-width="3.5"/>
  <path d="M50 27v8" stroke="#fff" stroke-width="3"/>
</g></svg>"""

def brand_markup(compact=False):
    tagline = "XENON LAMP MONITORING SYSTEM"
    if compact:
        return f"<div style='text-align:center'>{XENOVA_LOGO}<div class='xbrand'>XENOVA</div><div class='xsub'>{tagline}</div></div>"
    return f"<div class='x-login-card'>{XENOVA_LOGO}<div class='xbrand'>XENOVA</div><div class='xsub'>{tagline}</div><p class='x-tagline'>Predictive Maintenance Dashboard</p></div>"

def db_client():
    cfg = st.secrets.get("supabase", {})
    url, key = cfg.get("url"), cfg.get("publishable_key")
    if not url or not key:
        st.error("Isi [supabase] url dan publishable_key pada Streamlit Secrets.")
        st.stop()
    return create_client(url, key)

def status(pct):
    if pct >= 100: return "LIMIT REACHED", "limit"
    if pct >= 90: return "CRITICAL", "critical"
    if pct >= 75: return "WARNING", "warning"
    return "NORMAL", "normal"

def read_table(db, name):
    try:
        return pd.DataFrame(db.table(name).select("*").execute().data or [])
    except Exception as e:
        st.error(f"Gagal membaca {name}: {e}")
        return pd.DataFrame()

def make_excel(sheets):
    bio = BytesIO()
    with pd.ExcelWriter(bio, engine="openpyxl") as writer:
        for name, frame in sheets.items():
            frame.to_excel(writer, sheet_name=name[:31], index=False)
            ws = writer.sheets[name[:31]]
            ws.freeze_panes = "A2"
            ws.auto_filter.ref = ws.dimensions
            for col in ws.columns:
                width = max([len(str(c.value or "")) for c in col] + [12])
                ws.column_dimensions[col[0].column_letter].width = min(width + 2, 34)
    bio.seek(0)
    return bio.getvalue()

for k in ("access_token", "refresh_token", "user", "role"):
    st.session_state.setdefault("x_" + k, None)
st.session_state.setdefault("x_recovery_active", False)
st.session_state.setdefault("x_recovery_error", None)

db = db_client()

# Handle the one-time PKCE code returned by the Supabase password-recovery email.
# Keep the resulting session tokens in Streamlit session_state because Streamlit
# reruns the script after every form interaction.
recovery_code = st.query_params.get("code")
if recovery_code and not st.session_state.x_recovery_active:
    try:
        recovery_response = db.auth.exchange_code_for_session(recovery_code)
        recovery_session = getattr(recovery_response, "session", None)
        if not recovery_session:
            raise RuntimeError("Supabase tidak mengembalikan sesi pemulihan.")
        st.session_state.x_access_token = recovery_session.access_token
        st.session_state.x_refresh_token = recovery_session.refresh_token
        st.session_state.x_recovery_active = True
        st.session_state.x_recovery_error = None
    except Exception:
        st.session_state.x_recovery_active = False
        st.session_state.x_recovery_error = (
            "Tautan reset tidak valid atau sudah kedaluwarsa. Minta tautan reset yang baru."
        )
    finally:
        # Remove the one-time code from the visible URL after exchanging it.
        st.query_params.clear()

# Show any recovery-link error before the regular login page.
if st.session_state.x_recovery_error:
    st.error(st.session_state.x_recovery_error)

# Password recovery page must be handled before normal login/session checks.
if st.session_state.x_recovery_active:
    try:
        if not st.session_state.x_access_token or not st.session_state.x_refresh_token:
            raise RuntimeError("Sesi pemulihan tidak ditemukan. Minta tautan reset baru.")
        db.auth.set_session(
            st.session_state.x_access_token,
            st.session_state.x_refresh_token,
        )
    except Exception:
        st.session_state.x_recovery_active = False
        st.session_state.x_recovery_error = (
            "Sesi pemulihan tidak dapat dipulihkan. Minta tautan reset yang baru."
        )
        st.error(st.session_state.x_recovery_error)
        st.stop()

    st.markdown(brand_markup(), unsafe_allow_html=True)
    st.subheader("Buat Password Baru")
    st.caption("Gunakan password minimal 8 karakter.")
    with st.form("xenova_new_password"):
        new_password = st.text_input("Password baru", type="password")
        confirm_password = st.text_input("Ulangi password baru", type="password")
        save_password = st.form_submit_button(
            "SIMPAN PASSWORD",
            type="primary",
            use_container_width=True,
        )

    if save_password:
        if len(new_password) < 8:
            st.error("Password minimal 8 karakter.")
        elif new_password != confirm_password:
            st.error("Konfirmasi password belum sama.")
        else:
            try:
                db.auth.update_user({"password": new_password})
                try:
                    db.auth.sign_out()
                except Exception:
                    pass
                for key in ("access_token", "refresh_token", "user", "role"):
                    st.session_state["x_" + key] = None
                st.session_state.x_recovery_active = False
                st.session_state.x_recovery_error = None
                st.success(
                    "Password berhasil diperbarui. Silakan login menggunakan password baru."
                )
            except Exception as e:
                st.error(f"Password belum berhasil diperbarui: {e}")
    st.stop()

# Restore authenticated session
if st.session_state.x_access_token and st.session_state.x_refresh_token:
    try:
        db.auth.set_session(st.session_state.x_access_token, st.session_state.x_refresh_token)
        st.session_state.x_user = db.auth.get_user().user
    except Exception:
        for k in ("access_token", "refresh_token", "user", "role"):
            st.session_state["x_" + k] = None

# Login
if not st.session_state.x_user:
    st.markdown(brand_markup(), unsafe_allow_html=True)
    with st.form("login"):
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")
        go = st.form_submit_button("LOGIN", type="primary", use_container_width=True)

    if go:
        # Separate Supabase Auth from profile lookup so the real failure is visible.
        try:
            auth = db.auth.sign_in_with_password({
                "email": email.strip().lower(),
                "password": password,
            })
            if not getattr(auth, "user", None) or not getattr(auth, "session", None):
                raise RuntimeError("Supabase tidak mengembalikan user/session.")
        except Exception as e:
            st.error(f"Autentikasi Supabase gagal: {type(e).__name__}: {e}")
            st.stop()

        # Keep the authenticated session before checking the app profile.
        st.session_state.x_access_token = auth.session.access_token
        st.session_state.x_refresh_token = auth.session.refresh_token
        st.session_state.x_user = auth.user

        try:
            profile_rows = (
                db.table("user_profiles")
                .select("role")
                .eq("user_id", auth.user.id)
                .limit(1)
                .execute()
                .data or []
            )
            if not profile_rows:
                st.error(
                    "Email dan password diterima Supabase, tetapi profil XENOVA tidak ditemukan. "
                    "Periksa UID di public.user_profiles dan kebijakan RLS SELECT."
                )
                st.stop()
            role = str(profile_rows[0].get("role", "")).strip().lower()
            if role not in ("admin", "user"):
                st.error(f"Profil ditemukan, tetapi role tidak valid: {role or '(kosong)'}.")
                st.stop()
            st.session_state.x_role = role
            st.rerun()
        except Exception as e:
            st.error(
                "Autentikasi berhasil, tetapi aplikasi gagal membaca role dari "
                f"user_profiles: {type(e).__name__}: {e}"
            )
            st.stop()

    with st.expander("Lupa password?", expanded=False):
        st.caption("Kami akan mengirim tautan untuk membuat password baru ke email akun XENOVA.")
        with st.form("xenova_forgot_password"):
            recovery_email = st.text_input("Email akun", placeholder="nama@email.com")
            send_recovery = st.form_submit_button("KIRIM TAUTAN RESET", use_container_width=True)
        if send_recovery:
            if not recovery_email.strip():
                st.warning("Masukkan email akun terlebih dahulu.")
            else:
                try:
                    db.auth.reset_password_for_email(
                        recovery_email.strip(),
                        options={"redirect_to": "https://xenova-monitoring.streamlit.app/"},
                    )
                    st.success("Jika email terdaftar, tautan reset password akan dikirim. Periksa Inbox dan folder Spam.")
                except Exception:
                    st.error("Email reset belum dapat dikirim. Periksa konfigurasi URL Supabase atau coba lagi nanti.")
    st.stop()

# Verify role from database on each rerun
try:
    profile_rows = (
        db.table("user_profiles")
        .select("role")
        .eq("user_id", st.session_state.x_user.id)
        .limit(1)
        .execute()
        .data or []
    )
    if not profile_rows:
        raise RuntimeError("Tidak ada baris profil yang terlihat; periksa UID dan kebijakan RLS SELECT.")
    role = str(profile_rows[0].get("role", "")).strip().lower()
    if role not in ("admin", "user"):
        raise RuntimeError(f"Role tidak valid: {role or '(kosong)'}")
    st.session_state.x_role = role
except Exception as e:
    st.error(f"Profil XENOVA gagal dibaca: {type(e).__name__}: {e}")
    st.stop()
admin = role == "admin"
email = getattr(st.session_state.x_user, "email", "") or ""

with st.sidebar:
    st.markdown(brand_markup(compact=True), unsafe_allow_html=True)
    st.divider()
    st.caption(email)
    st.caption("Role: " + ("ADMIN" if admin else "PENGGUNA"))
    page = st.radio("MENU", ["Dashboard", "Data Perangkat", "Input Pengukuran", "Riwayat Penggantian", "Prediksi & Analisis", "Export Excel"])
    if st.button("Logout", use_container_width=True):
        try: db.auth.sign_out()
        except Exception: pass
        for k in ("access_token", "refresh_token", "user", "role"):
            st.session_state["x_" + k] = None
        st.rerun()

st.markdown("<div class='xbrand'>XENOVA</div><div class='xsub'>XENON LAMP MONITORING SYSTEM</div>", unsafe_allow_html=True)
devices = read_table(db, "xenon_devices")
measurements = read_table(db, "xenon_measurements")
replacements = read_table(db, "xenon_replacements")

if page == "Dashboard":
    st.title("Dashboard Monitoring")
    if devices.empty:
        st.info("Belum ada perangkat. Admin dapat menambahkan perangkat di menu Data Perangkat.")
    else:
        latest = pd.DataFrame()
        if not measurements.empty and {"device_id", "lifetime_hours"}.issubset(measurements.columns):
            sort_col = "measured_on" if "measured_on" in measurements.columns else "created_at"
            latest = measurements.sort_values(sort_col).groupby("device_id", as_index=False).tail(1)
        rows = []
        for _, d in devices.iterrows():
            found = latest[latest.device_id.astype(str) == str(d["id"])] if not latest.empty else pd.DataFrame()
            life = float(found.iloc[-1]["lifetime_hours"]) if not found.empty else 0.0
            limit_hours = float(d.get("lifetime_limit") or 0)
            pct = life / limit_hours * 100 if limit_hours > 0 else 0
            label, css = status(pct)
            rows.append({"Perangkat":d.get("device_name"),"Pabrikan":d.get("manufacturer"),"Lokasi":d.get("location"),"Lifetime (jam)":life,"Batas (jam)":limit_hours,"Pemakaian (%)":round(pct,1),"Status":label})
        report = pd.DataFrame(rows)
        a,b,c,d = st.columns(4)
        a.metric("Total Perangkat", len(devices))
        b.metric("Normal", int((report.Status == "NORMAL").sum()))
        c.metric("Warning / Critical", int(report.Status.isin(["WARNING","CRITICAL"]).sum()))
        d.metric("Limit Reached", int((report.Status == "LIMIT REACHED").sum()))
        st.dataframe(report, use_container_width=True, hide_index=True)
        for _, r in report[report.Status != "NORMAL"].iterrows():
            _, css = status(r["Pemakaian (%)"])
            st.markdown(f"<div class='{css}'>{r['Perangkat']}: {r['Status']} — {r['Pemakaian (%)']}% dari batas lifetime</div><br>", unsafe_allow_html=True)
    if not measurements.empty and {"measured_on","lux_avg"}.issubset(measurements.columns):
        plot = measurements.copy()
        plot["measured_on"] = pd.to_datetime(plot["measured_on"], errors="coerce")
        plot["lux_avg"] = pd.to_numeric(plot["lux_avg"], errors="coerce")
        plot = plot.dropna(subset=["measured_on","lux_avg"])
        if not plot.empty:
            st.subheader("Tren Intensitas Cahaya")
            st.plotly_chart(px.line(plot, x="measured_on", y="lux_avg", color="device_id" if "device_id" in plot else None, markers=True), use_container_width=True)

elif page == "Data Perangkat":
    st.title("Master Data Perangkat")
    if admin:
        with st.expander("Tambah perangkat", expanded=devices.empty):
            with st.form("device_form"):
                name = st.text_input("Nama perangkat *")
                maker = st.text_input("Pabrikan")
                model = st.text_input("Model")
                location = st.text_input("Lokasi")
                life_limit = st.number_input("Batas lifetime lampu (jam)", min_value=0.0, value=500.0, step=10.0)
                distance = st.number_input("Jarak pengukuran (cm)", min_value=0.0, value=5.0)
                angle = st.number_input("Sudut (derajat)", min_value=0.0)
                output = st.text_input("Output", "100%")
                meter = st.text_input("Lux meter")
                save = st.form_submit_button("Simpan perangkat", type="primary")
            if save:
                if not name.strip(): st.error("Nama perangkat wajib diisi.")
                else:
                    try:
                        db.table("xenon_devices").insert({"device_name":name.strip(),"manufacturer":maker,"model":model,"location":location,"lifetime_limit":life_limit,"distance_cm":distance,"angle_deg":angle,"output":output,"meter":meter}).execute()
                        st.success("Perangkat tersimpan."); st.rerun()
                    except Exception as e: st.error(f"Gagal menyimpan: {e}")
    else:
        st.info("Pengguna hanya dapat melihat master perangkat. Pengelolaan perangkat khusus Admin.")
    st.dataframe(devices, use_container_width=True, hide_index=True)
    if admin and not devices.empty:
        with st.expander("Hapus perangkat"):
            opts = {f"{r.get('device_name')} — {r.get('location','')}":r.get("id") for _,r in devices.iterrows()}
            choice = st.selectbox("Pilih perangkat", list(opts))
            confirm = st.checkbox("Saya memahami penghapusan perangkat dapat menghapus data terkait.")
            if st.button("Hapus perangkat", disabled=not confirm):
                try:
                    db.table("xenon_devices").delete().eq("id",opts[choice]).execute()
                    st.success("Perangkat dihapus."); st.rerun()
                except Exception as e: st.error(f"Gagal menghapus: {e}")

elif page == "Input Pengukuran":
    st.title("Input Pengukuran Lampu Xenon")
    if devices.empty:
        st.warning("Admin perlu menambahkan perangkat terlebih dahulu.")
    else:
        opts = {f"{r.get('device_name')} — {r.get('location','')}":r.get("id") for _,r in devices.iterrows()}
        with st.form("measurement_form"):
            choice = st.selectbox("Perangkat", list(opts))
            measured_on = st.date_input("Tanggal pengukuran", date.today())
            week = st.number_input("Minggu ke-", min_value=1, value=1)
            day = st.number_input("Hari ke-", min_value=1, value=1)
            lifetime = st.number_input("Lifetime terkini (jam)", min_value=0.0, step=1.0)
            x,y,z = st.columns(3)
            lux1=x.number_input("Lux 1",min_value=0.0); lux2=y.number_input("Lux 2",min_value=0.0); lux3=z.number_input("Lux 3",min_value=0.0)
            output=st.text_input("Output","100%")
            distance=st.number_input("Jarak (cm)",min_value=0.0,value=5.0)
            angle=st.number_input("Sudut (derajat)",min_value=0.0)
            guide=st.text_input("Light guide")
            notes=st.text_area("Catatan")
            save=st.form_submit_button("Simpan pengukuran",type="primary")
        if save:
            try:
                db.table("xenon_measurements").insert({"device_id":opts[choice],"measured_on":measured_on.isoformat(),"week_no":int(week),"day_no":int(day),"lifetime_hours":lifetime,"lux1":lux1,"lux2":lux2,"lux3":lux3,"lux_avg":float(np.mean([lux1,lux2,lux3])),"output":output,"distance_cm":distance,"angle_deg":angle,"guide":guide,"notes":notes}).execute()
                st.success("Pengukuran tersimpan."); st.rerun()
            except Exception as e: st.error(f"Gagal menyimpan: {e}")
    st.subheader("Data pengukuran")
    st.dataframe(measurements,use_container_width=True,hide_index=True)

elif page == "Riwayat Penggantian":
    st.title("Riwayat Penggantian Lampu")
    with st.form("replacement_form"):
        replaced_on=st.date_input("Tanggal penggantian",date.today())
        life=st.number_input("Lifetime saat penggantian (jam)",min_value=0.0)
        tech_limit=st.number_input("Batas teknis lampu (jam)",min_value=0.0,value=500.0)
        notes=st.text_area("Catatan")
        save=st.form_submit_button("Simpan riwayat",type="primary")
    if save:
        try:
            db.table("xenon_replacements").insert({"replaced_on":replaced_on.isoformat(),"lifetime_hours":life,"tech_limit_hours":tech_limit,"notes":notes}).execute()
            st.success("Riwayat tersimpan."); st.rerun()
        except Exception as e: st.error(f"Gagal menyimpan: {e}")
    st.dataframe(replacements,use_container_width=True,hide_index=True)

elif page == "Prediksi & Analisis":
    st.title("Prediksi Lifetime — Regresi Linier")
    if measurements.empty or devices.empty:
        st.info("Belum tersedia data perangkat dan pengukuran.")
    else:
        opts={f"{r.get('device_name')} — {r.get('location','')}":r.get("id") for _,r in devices.iterrows()}
        choice=st.selectbox("Pilih perangkat",list(opts))
        data=measurements.copy()
        if "device_id" in data: data=data[data.device_id.astype(str)==str(opts[choice])]
        data["measured_on"]=pd.to_datetime(data["measured_on"],errors="coerce")
        data["lifetime_hours"]=pd.to_numeric(data["lifetime_hours"],errors="coerce")
        data=data.dropna(subset=["measured_on","lifetime_hours"]).sort_values("measured_on")
        if len(data)<2:
            st.info("Diperlukan minimal dua pengukuran pada perangkat yang sama.")
        else:
            days=(data.measured_on-data.measured_on.min()).dt.days.to_numpy().reshape(-1,1)
            model=LinearRegression().fit(days,data.lifetime_hours.to_numpy())
            rate=float(model.coef_[0]); current=float(data.iloc[-1].lifetime_hours)
            dev=devices[devices.id.astype(str)==str(opts[choice])].iloc[0]
            limit_hours=float(dev.get("lifetime_limit") or 0)
            st.metric("Tren lifetime",f"{rate:.2f} jam/hari")
            if rate>0 and limit_hours>current:
                remaining=(limit_hours-current)/rate
                target=data.measured_on.max()+pd.to_timedelta(remaining,unit="D")
                st.metric("Estimasi mencapai batas lifetime",target.strftime("%d %B %Y"))
                st.caption(f"Estimasi sekitar {remaining:.0f} hari berdasarkan tren data yang tersedia; bukan kepastian umur lampu.")
            else: st.warning("Data belum menunjukkan tren kenaikan positif atau batas lifetime telah tercapai.")
            fig=px.scatter(data,x="measured_on",y="lifetime_hours",title="Data aktual dan tren regresi")
            fig.add_scatter(x=data.measured_on,y=model.predict(days),mode="lines",name="Regresi linier")
            st.plotly_chart(fig,use_container_width=True)

elif page == "Export Excel":
    st.title("Export Laporan XENOVA")
    sheets={"Device List":devices,"Measurements":measurements,"Replacements":replacements}
    warning_rows=[]
    for _,dev in devices.iterrows():
        current=0.0
        if not measurements.empty and "device_id" in measurements:
            subset=measurements[measurements.device_id.astype(str)==str(dev.get("id"))].copy()
            if not subset.empty:
                sort_col="measured_on" if "measured_on" in subset else "created_at"
                subset=subset.sort_values(sort_col)
                current=float(pd.to_numeric(subset.iloc[-1].get("lifetime_hours"),errors="coerce") or 0)
        limit_hours=float(dev.get("lifetime_limit") or 0)
        pct=current/limit_hours*100 if limit_hours>0 else 0
        label,_=status(pct)
        warning_rows.append({"device_name":dev.get("device_name"),"location":dev.get("location"),"lifetime_hours":current,"lifetime_limit":limit_hours,"usage_percent":round(pct,1),"status":label})
    sheets["Warning Report"]=pd.DataFrame(warning_rows)
    st.download_button("⬇️ Download Excel (.xlsx)",data=make_excel(sheets),file_name=f"XENOVA_Report_{date.today().isoformat()}.xlsx",mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",type="primary",use_container_width=True)
    st.caption("Workbook berisi Device List, Measurements, Replacements, dan Warning Report.")
