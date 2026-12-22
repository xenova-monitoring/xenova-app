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
