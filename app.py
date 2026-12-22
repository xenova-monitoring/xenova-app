import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
from supabase import create_client
from datetime import date
from io import BytesIO
from sklearn.linear_model import LinearRegression

st.set_page_config(page_title="XENOVA | Xenon Monitoring", page_icon="💡", layout="wide")
st.markdown("""
<style>
.stApp{background:#F7F9FC}.xbrand{font-size:2rem;font-weight:850;letter-spacing:2px;color:#1769AA}
.xsub{font-size:.78rem;letter-spacing:1.3px;color:#64748B}
[data-testid="stSidebar"]{background:white;border-right:1px solid #E5EAF1}
.block-container{padding-top:1.4rem}
.normal{background:#E8F7EF;color:#137A45;padding:10px;border-radius:9px}
.warning{background:#FFF4D8;color:#8A5A00;padding:10px;border-radius:9px}
.critical{background:#FCE9DF;color:#A84316;padding:10px;border-radius:9px}
.limit{background:#FDE8E8;color:#B42318;padding:10px;border-radius:9px}
</style>
""", unsafe_allow_html=True)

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

db = db_client()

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
    st.markdown("<div style='max-width:460px;margin:6vh auto;background:white;padding:30px;border:1px solid #E5EAF1;border-radius:18px;text-align:center'><div style='font-size:48px'>💡</div><div class='xbrand'>XENOVA</div><div class='xsub'>XENON LAMP MONITORING SYSTEM</div><p style='color:#64748B'>Predictive Maintenance Dashboard</p></div>", unsafe_allow_html=True)
    with st.form("login"):
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")
        go = st.form_submit_button("LOGIN", type="primary", use_container_width=True)
    if go:
        try:
            auth = db.auth.sign_in_with_password({"email": email.strip(), "password": password})
            st.session_state.x_access_token = auth.session.access_token
            st.session_state.x_refresh_token = auth.session.refresh_token
            st.session_state.x_user = auth.user
            prof = db.table("user_profiles").select("role").eq("user_id", auth.user.id).single().execute()
            st.session_state.x_role = prof.data["role"]
            st.rerun()
        except Exception:
            st.error("Login gagal. Periksa email, password, dan role akun.")
    st.stop()

# Verify role from database on each rerun
try:
    profile = db.table("user_profiles").select("role").eq("user_id", st.session_state.x_user.id).single().execute()
    role = profile.data["role"]
    st.session_state.x_role = role
except Exception:
    st.error("Profil tidak ditemukan atau akses ditolak. Hubungi Admin.")
    st.stop()
admin = role == "admin"
email = getattr(st.session_state.x_user, "email", "") or ""

with st.sidebar:
    st.markdown("<div style='text-align:center'><div style='font-size:40px'>💡</div><div class='xbrand'>XENOVA</div><div class='xsub'>XENON LAMP MONITORING</div></div>", unsafe_allow_html=True)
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

