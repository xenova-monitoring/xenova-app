# XENOVA – Xenon Lamp Monitoring System

Aplikasi monitoring lampu xenon berbasis Streamlit dan Supabase.

## Fitur v1
- Master data banyak perangkat.
- Pencatatan lifetime dan tiga pembacaan lux.
- Status otomatis: Normal (<75%), Warning (75–<90%), Critical (90–<100%), Limit Reached (>=100%).
- Riwayat penggantian.
- Grafik tren lux dan regresi linier sederhana.
- Ekspor data CSV.

## Persiapan database
Pastikan tabel `xenon_devices` memiliki kolom:
`id, device_name, manufacturer, model, location, lifetime_limit, distance_cm, angle_deg, output, meter, created_at`.

Tabel `xenon_measurements` harus memiliki:
`id, device_id, measured_on, lifetime_hours, lux1, lux2, lux3, lux_avg, output, distance_cm`.
Kolom lain yang sudah ada boleh tetap dipertahankan.

Tabel `xenon_replacements` harus memiliki:
`id, device_id, replaced_on, lifetime_hours, tech_limit_hours, notes, created_at`.

Jika nama/tipe kolom berbeda, sesuaikan sebelum menjalankan aplikasi.

## Keamanan Supabase
Aplikasi ini berjalan di server Streamlit dan menggunakan `service_role_key` melalui Streamlit Secrets. **Jangan pernah mengunggah service role key ke GitHub, membagikannya, atau menaruhnya di file Python.** Service role key memiliki akses istimewa dan dapat melewati RLS. Pastikan hanya disimpan di Secrets pada deployment tepercaya. Jangan gunakan anon key untuk operasi tulis jika RLS belum memiliki policy yang tepat.

## Menjalankan lokal
1. Install Python 3.10 atau lebih baru.
2. Buat virtual environment (opsional tetapi disarankan).
3. Jalankan `pip install -r requirements.txt`.
4. Buat `.streamlit/secrets.toml` (salin dari `secrets.toml.example`) dan isi URL serta service role key.
5. Jalankan `streamlit run app.py`.

## Catatan
Prediksi regresi linier hanya menampilkan tren lux terhadap lifetime dari data yang tersedia. Model memerlukan minimal dua pengukuran dan tidak boleh dianggap sebagai penentu keselamatan atau pengganti pemeriksaan teknis.
