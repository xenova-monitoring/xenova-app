import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
from supabase import create_client
from datetime import date
from sklearn.linear_model import LinearRegression
from io import BytesIO

st.set_page_config(page_title="XENOVA | Xenon Monitoring", page_icon="💡", layout="wide")

st.markdown("""
<style>
.stApp { background: #F7F9FC; }
section[data-testid="stSidebar"] { background: #FFFFFF; border-right: 1px solid #E5EAF1; }
.block-container { padding-top: 1.6rem; }
.x-title { color:#1769AA; font-weight:800; letter-spacing:1px; font-size:2rem; }
.x-sub { color:#64748B; font-size:.82rem; }
.metric-card { background:white; padding:16px 18px; border:1px solid #E5EAF1; border-radius:14px; }
.alert-normal { background:#E8F7EF; color:#137A45; padding:12px 14px; border-radius:10px; }
.alert-warning { background:#FFF4D8; color:#8A5A00; padding:12px 14px; border-radius:10px; }
.alert-critical { background:#FCE9DF; color:#A84316; padding:12px 14px; border-radius:10px; }
.alert-limit { background:#FDE8E8; color:#B42318; padding:12px 14px; border-radius:10px; }
</style>
""", unsafe_allow_html=True)

st.sidebar.markdown('<div class="x-title">XENOVA</div><div class="x-sub">XENON LAMP MONITORING SYSTEM</div>', unsafe_allow_html=True)
st.sidebar.divider()

def connect():
    try:
        url = st.secrets["supabase"]["url"]
        key = st.secrets["supabase"]["service_role_key"]
        return create_client(url, key)
    except Exception as e:
        st.error("Koneksi Supabase belum dikonfigurasi. Isi .streamlit/secrets.toml sesuai panduan README.")
        st.stop()

supabase = connect()

def fetch(table, order=None):
    q = supabase.table(table).select("*")
    if order:
        q = q.order(order, desc=True)
    return pd.DataFrame(q.execute().data or [])

def status_for(pct):
    if pct >= 100: return "LIMIT REACHED", "limit"
    if pct >= 90: return "CRITICAL", "critical"
    if pct >= 75: return "WARNING", "warning"
    return "NORMAL", "normal"

def device_label(row):
    parts = [str(row.get("device_name") or "Unnamed device")]
    if row.get("manufacturer"): parts.append(str(row["manufacturer"]))
    if row.get("model"): parts.append(str(row["model"]))
    return " · ".join(parts)

st.sidebar.caption("NAVIGATION")
page = st.sidebar.radio("Menu", ["Dashboard", "Device Management", "Lifetime & Lux Measurement",
                                 "Predictive Maintenance", "Measurement History",
                                 "Replacement History", "Reports & Export"])

try:
    devices = fetch("xenon_devices", "created_at")
    measurements = fetch("xenon_measurements", "measured_on")
    replacements = fetch("xenon_replacements", "replaced_on")
except Exception as e:
    st.error(f"Gagal membaca database: {e}")
    st.stop()

if not devices.empty:
    devices["label"] = devices.apply(device_label, axis=1)
else:
    devices = pd.DataFrame(columns=["id","device_name","manufacturer","model","location","lifetime_limit","label"])

st.markdown('<div class="x-title">XENOVA</div><div class="x-sub">XENON LAMP MONITORING SYSTEM</div>', unsafe_allow_html=True)
st.write("")

if page == "Device Management":
    st.header("Device Management")
    with st.form("device_form", clear_on_submit=True):
        c1,c2 = st.columns(2)
        name = c1.text_input("Device name *", placeholder="Contoh: Endoscopy Processor")
        manufacturer = c2.text_input("Manufacturer", placeholder="Contoh: Olympus")
        model = c1.text_input("Model / Type", placeholder="Contoh: CLV-180")
        location = c2.text_input("Location", placeholder="Contoh: Endoscopy Unit")
        limit = c1.number_input("Technical lifetime limit (hours) *", min_value=1.0, value=500.0, step=10.0)
        distance = c2.number_input("Measurement distance (cm)", min_value=0.0, value=5.0, step=0.5)
        angle = c1.number_input("Measurement angle (degree)", value=0.0, step=1.0)
        output = c2.text_input("Lamp output", value="100%")
        meter = st.text_input("Lux meter / measurement instrument")
        save = st.form_submit_button("Save device", type="primary")
        if save:
            if not name.strip():
                st.error("Device name wajib diisi.")
            else:
                try:
                    supabase.table("xenon_devices").insert({
                        "device_name":name.strip(),"manufacturer":manufacturer.strip() or None,
                        "model":model.strip() or None,"location":location.strip() or None,
                        "lifetime_limit":limit,"distance_cm":distance,"angle_deg":angle,
                        "output":output.strip() or None,"meter":meter.strip() or None
                    }).execute()
                    st.success("Perangkat berhasil disimpan.")
                    st.rerun()
                except Exception as e: st.error(f"Gagal menyimpan perangkat: {e}")
    st.subheader("Registered devices")
    st.dataframe(devices.drop(columns=["label"], errors="ignore"), use_container_width=True, hide_index=True)

elif page == "Lifetime & Lux Measurement":
    st.header("Lifetime & Lux Measurement")
    if devices.empty:
        st.info("Tambahkan perangkat terlebih dahulu melalui Device Management.")
    else:
        labels = devices["label"].tolist()
        chosen = st.selectbox("Select device", labels)
        d = devices.loc[devices["label"] == chosen].iloc[0]
        with st.form("measurement_form", clear_on_submit=True):
            measured_on = st.date_input("Measurement date", value=date.today())
            lifetime = st.number_input("Current cumulative lifetime (hours)", min_value=0.0, step=1.0)
            c1,c2,c3 = st.columns(3)
            lux1 = c1.number_input("Lux reading 1", min_value=0.0, step=1.0)
            lux2 = c2.number_input("Lux reading 2", min_value=0.0, step=1.0)
            lux3 = c3.number_input("Lux reading 3", min_value=0.0, step=1.0)
            output = st.text_input("Lamp output", value=str(d.get("output") or "100%"))
            distance = st.number_input("Distance (cm)", min_value=0.0, value=float(d.get("distance_cm") or 5), step=0.5)
            save = st.form_submit_button("Save measurement", type="primary")
            if save:
                vals = [x for x in [lux1,lux2,lux3] if x > 0]
                avg = float(np.mean(vals)) if vals else None
                try:
                    supabase.table("xenon_measurements").insert({
                        "device_id":d["id"],"measured_on":str(measured_on),
                        "lifetime_hours":lifetime,"lux1":lux1,"lux2":lux2,"lux3":lux3,
                        "lux_avg":avg,"output":output,"distance_cm":distance
                    }).execute()
                    st.success("Pengukuran berhasil disimpan.")
                    st.rerun()
                except Exception as e: st.error(f"Gagal menyimpan pengukuran. Periksa struktur kolom tabel dan policy Supabase: {e}")

elif page == "Replacement History":
    st.header("Replacement History")
    if devices.empty:
        st.info("Tambahkan perangkat terlebih dahulu.")
    else:
        d = devices.iloc[0]
        labels = devices["label"].tolist()
        chosen = st.selectbox("Select device", labels, key="replace_device")
        d = devices.loc[devices["label"] == chosen].iloc[0]
        with st.form("replacement_form", clear_on_submit=True):
            replaced_on = st.date_input("Replacement date", value=date.today())
            life = st.number_input("Lifetime at replacement (hours)", min_value=0.0, step=1.0)
            tech_limit = st.number_input("Technical lifetime limit (hours)", min_value=1.0, value=float(d.get("lifetime_limit") or 500))
            notes = st.text_area("Notes")
            save = st.form_submit_button("Save replacement", type="primary")
            if save:
                try:
                    supabase.table("xenon_replacements").insert({
                        "device_id":d["id"],"replaced_on":str(replaced_on),
                        "lifetime_hours":life,"tech_limit_hours":tech_limit,"notes":notes
                    }).execute()
                    st.success("Riwayat penggantian berhasil disimpan.")
                    st.rerun()
                except Exception as e: st.error(f"Gagal menyimpan riwayat: {e}")
    st.dataframe(replacements, use_container_width=True, hide_index=True)

elif page == "Measurement History":
    st.header("Measurement History")
    if not measurements.empty and not devices.empty and "device_id" in measurements:
        measurements = measurements.merge(devices[["id","label"]], left_on="device_id", right_on="id", how="left")
    st.dataframe(measurements, use_container_width=True, hide_index=True)

elif page == "Predictive Maintenance":
    st.header("Predictive Maintenance")
    if measurements.empty or devices.empty or "device_id" not in measurements:
        st.info("Data perangkat dan minimal dua pengukuran diperlukan untuk membuat model tren.")
    else:
        labels = devices["label"].tolist()
        chosen = st.selectbox("Select device", labels, key="predict_device")
        d = devices.loc[devices["label"] == chosen].iloc[0]
        data = measurements[measurements["device_id"] == d["id"]].copy()
        data = data.dropna(subset=["lifetime_hours","lux_avg"]).sort_values("lifetime_hours")
        if len(data) < 2:
            st.warning("Minimal dua data pengukuran dengan lifetime dan lux rata-rata diperlukan.")
        else:
            model = LinearRegression().fit(data[["lifetime_hours"]], data["lux_avg"])
            limit = float(d.get("lifetime_limit") or 0)
            predicted = float(model.predict(pd.DataFrame({"lifetime_hours":[limit]}))[0])
            st.metric("Predicted lux at lifetime limit", f"{predicted:,.1f} lux")
            fig = px.scatter(data, x="lifetime_hours", y="lux_avg", title="Measured lux vs cumulative lifetime")
            xs = np.linspace(float(data["lifetime_hours"].min()), max(limit,float(data["lifetime_hours"].max())), 100)
            fig.add_scatter(x=xs, y=model.predict(pd.DataFrame({"lifetime_hours":xs})), mode="lines", name="Linear trend")
            fig.add_vline(x=limit, line_dash="dash", annotation_text=f"Lifetime limit: {limit:g} h")
            st.plotly_chart(fig, use_container_width=True)
            st.caption("Model ini menunjukkan tren berdasarkan data yang tersedia; hasil bukan pengganti evaluasi teknis atau rekomendasi produsen.")

elif page == "Reports & Export":
    st.header("Reports & Export")
    for title, df in [("Devices",devices),("Measurements",measurements),("Replacements",replacements)]:
        st.subheader(title)
        st.dataframe(df, use_container_width=True, hide_index=True)
        st.download_button(f"Download {title} CSV", df.to_csv(index=False).encode("utf-8"), file_name=f"xenova_{title.lower()}.csv", mime="text/csv")

else:
    st.header("Monitoring Dashboard")
    total_devices = len(devices)
    total_measurements = len(measurements)
    total_replacements = len(replacements)
    c1,c2,c3 = st.columns(3)
    c1.metric("Registered devices", total_devices)
    c2.metric("Measurements", total_measurements)
    c3.metric("Replacement records", total_replacements)

    if devices.empty:
        st.info("Belum ada perangkat. Buka Device Management untuk mendaftarkan perangkat pertama.")
    else:
        st.subheader("Device status")
        rows = []
        for _, d in devices.iterrows():
            m = measurements[measurements.get("device_id", pd.Series(dtype=str)) == d["id"]] if not measurements.empty and "device_id" in measurements else pd.DataFrame()
            current = float(m.sort_values("measured_on").iloc[-1]["lifetime_hours"]) if not m.empty else 0.0
            limit = float(d.get("lifetime_limit") or 0)
            pct = current / limit * 100 if limit > 0 else 0
            status, css = status_for(pct)
            rows.append({"Device":device_label(d),"Lifetime (h)":current,"Limit (h)":limit,"Used (%)":round(pct,1),"Remaining (h)":max(limit-current,0),"Status":status})
        status_df = pd.DataFrame(rows)
        st.dataframe(status_df, use_container_width=True, hide_index=True)
        for _, r in status_df.iterrows():
            status, css = status_for(r["Used (%)"])
            if css == "normal":
                st.markdown(f'<div class="alert-normal">🟢 <b>{r["Device"]}</b> — NORMAL · {r["Used (%)"]:.1f}% used · {r["Remaining (h)"]:.1f} h remaining</div>', unsafe_allow_html=True)
            elif css == "warning":
                st.markdown(f'<div class="alert-warning">🟡 <b>{r["Device"]}</b> — WARNING · {r["Used (%)"]:.1f}% used · Plan inspection/replacement.</div>', unsafe_allow_html=True)
            elif css == "critical":
                st.markdown(f'<div class="alert-critical">🟠 <b>{r["Device"]}</b> — CRITICAL · {r["Used (%)"]:.1f}% used · Evaluate replacement promptly.</div>', unsafe_allow_html=True)
            else:
                st.markdown(f'<div class="alert-limit">🔴 <b>{r["Device"]}</b> — LIMIT REACHED · Technical lifetime limit reached or exceeded.</div>', unsafe_allow_html=True)
        if not measurements.empty and "lux_avg" in measurements:
            st.subheader("Lux measurement trend")
            plotdata = measurements.copy()
            if "device_id" in plotdata:
                plotdata = plotdata.merge(devices[["id","label"]], left_on="device_id", right_on="id", how="left")
                fig = px.line(plotdata.sort_values("measured_on"), x="measured_on", y="lux_avg", color="label", markers=True)
            else:
                fig = px.line(plotdata.sort_values("measured_on"), x="measured_on", y="lux_avg", markers=True)
            st.plotly_chart(fig, use_container_width=True)
