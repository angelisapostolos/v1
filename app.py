import streamlit as st
import pandas as pd
import numpy as np
from fpdf import FPDF
import os
import urllib.request

# --- CONFIGURATION ---
st.set_page_config(page_title="OCW Expert Premium", layout="wide")

# --- PREMIUM UI CSS ---
st.markdown("""
    <style>
    .main { background-color: #f8f9fa; }
    .stMetric {
        background-color: #ffffff;
        padding: 18px;
        border-radius: 15px;
        box-shadow: 0 4px 12px rgba(0,0,0,0.08);
        border-bottom: 4px solid #004a99;
    }
    .stButton>button {
        border-radius: 10px;
        background-color: #004a99 !important;
        color: white !important;
        height: 3.5em;
        font-weight: 600;
        width: 100%;
    }
    </style>
    """, unsafe_allow_html=True)

# --- ΣΥΝΑΡΤΗΣΕΙΣ ---
def fmt(amount):
    return f"{amount:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

def get_elstat_edd(family_size, monthly_rent=0):
    base = {1: 6444, 2: 10872, 3: 13512, 4: 16164, 5: 18816}
    annual = base.get(family_size, 18816 + (family_size-5)*2652)
    return annual + (monthly_rent * 12)

# --- SIDEBAR ---
with st.sidebar:
    st.title("🏛️ Παράμετροι Αίτησης")
    client_name = st.text_input("Ονοματεπώνυμο Οφειλέτη", "Ιωάννης Παπαδόπουλος")
    age = st.number_input("Ηλικία", 18, 90, 45)
    
    st.divider()
    st.header("1. Οφειλές Δημοσίου")
    aade_cap = st.number_input("Κεφάλαιο ΑΑΔΕ", 0.0)
    aade_extra = st.number_input("Προσαυξήσεις ΑΑΔΕ", 0.0)
    efka_cap = st.number_input("Κεφάλαιο ΕΦΚΑ", 0.0)
    efka_extra = st.number_input("Προσαυξήσεις ΕΦΚΑ", 0.0)

    st.header("2. Χρηματοδοτικοί Φορείς")
    num_banks = st.slider("Αριθμός Πιστωτών", 0, 7, 1)
    bank_data = []
    for i in range(num_banks):
        with st.expander(f"Πιστωτής {i+1}"):
            bn = st.text_input(f"Όνομα {i+1}", f"Πιστωτής {i+1}", key=f"bn{i}")
            bc = st.number_input(f"Κεφάλαιο {i+1}", 0.0, key=f"bc{i}")
            bi = st.number_input(f"Τόκοι {i+1}", 0.0, key=f"bi{i}")
            bank_data.append({"name": bn, "total": bc + bi})

    st.header("3. Οικονομικά & Οικογένεια")
    debtor_inc = st.number_input("Ετήσιο Εισόδημα", 0.0)
    debtor_assets = st.number_input("Αξία Ακινήτων", 0.0)
    has_spouse = st.checkbox("Σύζυγος")
    sp_inc = st.number_input("Εισόδημα Συζύγου", 0.0) if has_spouse else 0.0
    sp_ast = st.number_input("Ακίνητα Συζύγου", 0.0) if has_spouse else 0.0
    kids = st.number_input("Τέκνα", 0, 10, 0)
    cash = st.number_input("Ρευστά Διαθέσιμα", 0.0)

# --- ΥΠΟΛΟΓΙΣΜΟΙ ---
total_inc = debtor_inc + sp_inc
fam_size = (2 if has_spouse else 1) + kids
edd = get_elstat_edd(fam_size)
monthly_disp = max(0.0, (total_inc - edd) / 12)

liq_floor = ((debtor_assets + sp_ast) * 0.90) + cash
r = 0.05/12
npv = monthly_disp * ((1 - (1 + r)**-240) / r) if monthly_disp > 0 else 0
mdaxo = max(liq_floor, npv)

t_aade = aade_cap + aade_extra
t_efka = efka_cap + efka_extra
t_state = t_aade + t_efka
t_banks = sum(b['total'] for b in bank_data)
grand_total = t_state + t_banks

haircut = max(0.0, grand_total - mdaxo)
m_limit = max(12, (85 - age) * 12)
m_st = min(240, m_limit)
m_bk = min(420, m_limit)

# Κατανομή Κουρέματος
st_share_h = haircut * (t_state/grand_total) if grand_total > 0 else 0
bk_share_h = haircut - st_share_h

# Υπολογισμός Δόσεων (Ελάχιστο 50€)
st_repay = max(0.0, t_state - st_share_h)
bk_repay = max(0.0, t_banks - bk_share_h)
inst_st = max(50.0, st_repay / m_st) if st_repay > 0 else 0
inst_bk = max(50.0, bk_repay / m_bk) if bk_repay > 0 else 0
total_monthly = inst_st + inst_bk

# DTI%
dti = (total_monthly / (total_inc/12) * 100) if total_inc > 0 else 0

# ΕΥΑΛΩΤΟΤΗΤΑ
inc_limit = min(21000, 7000 + (fam_size-1)*3500)
ast_limit = min(180000, 120000 + (fam_size-1)*15000)
is_vulnerable = (total_inc <= inc_limit) and (debtor_assets + sp_ast <= ast_limit)

# --- DASHBOARD ---
st.title("🛡️ OCW Expert Premium")
c1, c2, c3, c4 = st.columns(4)
c1.metric("Συνολική Διαγραφή", f"{fmt(haircut)} €")
c2.metric("Μηνιαία Δόση", f"{fmt(total_monthly)} €")
c3.metric("DTI Ratio", f"{dti:.1f}%")
c4.metric("Liquidation Floor", f"{fmt(liq_floor)} €")

st.divider()
if is_vulnerable: st.success(f"✅ **ΕΥΑΛΩΤΟΣ ΟΦΕΙΛΕΤΗΣ** (Όριο: {fmt(inc_limit)} €)")
else: st.warning("❌ **ΜΗ ΕΥΑΛΩΤΟΣ ΟΦΕΙΛΕΤΗΣ**")
st.divider()

# --- ΠΙΝΑΚΑΣ ΠΙΣΤΩΤΩΝ ---
st.subheader("📊 Ανάλυση ανά Πιστωτή")
res_list = []
if t_aade > 0:
    h = st_share_h * (t_aade/t_state)
    res_list.append({"Πιστωτής": "ΑΑΔΕ", "Αρχικό": t_aade, "Διαγραφή": h, "Ρυθμιζόμενο": t_aade-h, "Δόσεις": int(m_st), "Μην. Δόση": inst_st * (t_aade/t_state)})
if t_efka > 0:
    h = st_share_h * (t_efka/t_state)
    res_list.append({"Πιστωτής": "ΕΦΚΑ", "Αρχικό": t_efka, "Διαγραφή": h, "Ρυθμιζόμενο": t_efka-h, "Δόσεις": int(m_st), "Μην. Δόση": inst_st * (t_efka/t_state)})
for b in bank_data:
    if b['total'] > 0:
        h = bk_share_h * (b['total']/t_banks) if t_banks > 0 else 0
        res_list.append({"Πιστωτής": b['name'], "Αρχικό": b['total'], "Διαγραφή": h, "Ρυθμιζόμενο": b['total']-h, "Δόσεις": int(m_bk), "Μην. Δόση": inst_bk * (b['total']/t_banks) if t_banks > 0 else 0})

df_display = pd.DataFrame(res_list)
if not df_display.empty:
    for col in ["Αρχικό", "Διαγραφή", "Ρυθμιζόμενο", "Μην. Δόση"]:
        df_display[col] = df_display[col].apply(fmt)
    st.table(df_display)

# --- PDF EXPORT ---
if st.button("📄 Εξαγωγή Report σε PDF"):
    try:
        font_url = "https://github.com/reingart/pyfpdf/raw/master/font/DejaVuSans.ttf"
        font_file = "DejaVuSans.ttf"
        if not os.path.exists(font_file):
            urllib.request.urlretrieve(font_url, font_file)

        pdf = FPDF()
        pdf.add_page()
        pdf.add_font('DejaVu', '', font_file, uni=True)
        pdf.set_font('DejaVu', '', 16)
        
        pdf.cell(0, 10, "ΕΚΘΕΣΗ ΑΝΑΔΙΑΡΘΡΩΣΗΣ ΟΦΕΙΛΩΝ", ln=True, align='C')
        pdf.ln(10)
        pdf.set_font('DejaVu', '', 11)
        pdf.cell(0, 8, f"Οφειλέτης: {client_name}", ln=True)
        pdf.cell(0, 8, f"Συνολικό Κούρεμα: {fmt(haircut)} €", ln=True)
        pdf.cell(0, 8, f"Μηνιαία Δόση: {fmt(total_monthly)} €", ln=True)
        pdf.cell(0, 8, f"DTI: {dti:.1f}%", ln=True)
        pdf.ln(5)
        
        pdf.set_font('DejaVu', '', 9)
        for _, r in df_display.iterrows():
            line = f"- {r['Πιστωτής']}: {r['Ρυθμιζόμενο']} € σε {r['Δόσεις']} δόσεις ({r['Μην. Δόση']} €/μήνα)"
            pdf.cell(0, 7, line, ln=True)

        temp_p = "report_ocw.pdf"
        pdf.output(temp_p)
        with open(temp_p, "rb") as f:
            st.download_button(label="📥 Λήψη PDF", data=f.read(), file_name=f"OCW_{client_name}.pdf", mime="application/pdf")
        os.remove(temp_p)
    except Exception as e:
        st.error(f"Σφάλμα: {e}")