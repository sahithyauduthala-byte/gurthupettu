import io
import re
from datetime import date

import streamlit as st
import speech_recognition as sr
from gtts import gTTS

from database import init_db, add_transaction, get_customers, get_transactions, get_summary, get_balance

st.set_page_config(page_title="Gurthupettu", page_icon="📒", layout="wide")
init_db()

st.title("📒 Gurthupettu")
st.caption("Your voice-powered digital notebook for small businesses")
st.info("Prototype note: review every voice-recognized transaction before saving it.")

def speak(text, lang="en"):
    try:
        audio = io.BytesIO()
        gTTS(text=text, lang=lang).write_to_fp(audio)
        st.audio(audio.getvalue(), format="audio/mp3")
    except Exception:
        st.caption("Voice playback is unavailable. The written response is shown above.")

def parse_command(command):
    """Basic demo parser for English and common Telugu-English/Hinglish phrases."""
    text = command.lower().strip()
    amount_match = re.search(r"(?<!\w)(\d+(?:\.\d{1,2})?)(?!\w)", text)
    if not amount_match:
        return None, None, None, "I couldn't find an amount. Please say the amount clearly."

    amount = float(amount_match.group(1))
    payment_words = ["paid", "pay", "payment", "paid me", "ichadu", "ichindi", "kattadu", "jama"]
    credit_words = ["udhaar", "appu", "credit", "borrow", "add", "raayi", "rayi"]

    kind = "payment" if any(word in text for word in payment_words) else "credit"
    remove_words = [
        "rupees", "rupee", "rs", "inr", "udhaar", "appu", "credit", "borrow",
        "add", "raayi", "rayi", "paid", "pay", "payment", "me", "ichadu",
        "ichindi", "kattadu", "jama", "ki", "for", "the", "customer"
    ]
    name = text.replace(amount_match.group(1), " ")
    for word in remove_words:
        name = re.sub(r"\b" + re.escape(word) + r"\b", " ", name)
    name = re.sub(r"\s+", " ", name).strip(" ,.-")
    if not name:
        return None, None, None, "I couldn't identify the customer's name. Please enter it manually."
    return name.title(), amount, kind, None

def transcribe_audio(audio_file, language):
    recognizer = sr.Recognizer()
    try:
        with sr.AudioFile(io.BytesIO(audio_file.getvalue())) as source:
            audio = recognizer.record(source)
        return recognizer.recognize_google(audio, language=language)
    except sr.UnknownValueError:
        return None
    except sr.RequestError:
        st.error("Speech recognition service is unavailable. Check your internet connection or use manual entry.")
        return None
    except Exception as exc:
        st.error(f"Could not process audio: {exc}")
        return None

with st.sidebar:
    st.header("Settings")
    language_label = st.selectbox("Voice language", ["English", "Telugu", "Hindi"])
    language_codes = {"English": "en-IN", "Telugu": "te-IN", "Hindi": "hi-IN"}
    tts_codes = {"English": "en", "Telugu": "te", "Hindi": "hi"}
    selected_language = language_codes[language_label]
    st.caption("Speech recognition requires an internet connection. Accent and noisy-audio accuracy may vary.")

summary = get_summary()
c1, c2, c3 = st.columns(3)
c1.metric("Credit added today", f"₹{summary['credit']:.2f}")
c2.metric("Payments received today", f"₹{summary['payments']:.2f}")
c3.metric("Total outstanding", f"₹{summary['outstanding']:.2f}")

st.divider()
tab_voice, tab_manual, tab_customers, tab_history = st.tabs(
    ["🎙️ Voice notebook", "✍️ Manual entry", "👥 Customers", "📜 Transactions"]
)

with tab_voice:
    st.subheader("Speak a transaction")
    st.write('Examples: "Ramesh ki 200 rupees udhaar raayi" or "Ramesh paid 100 rupees".')
    audio_value = st.audio_input("Record your voice command")
    if audio_value is not None:
        if st.button("Convert speech to text"):
            transcript = transcribe_audio(audio_value, selected_language)
            if transcript:
                st.session_state["transcript"] = transcript
    transcript = st.text_area("Review or correct what the app heard", key="transcript",
                              placeholder="Your recognized words will appear here...")
    if st.button("Understand command"):
        customer, amount, kind, error = parse_command(transcript)
        if error:
            st.warning(error)
        else:
            st.session_state["pending_voice"] = {
                "customer": customer, "amount": amount, "kind": kind
            }
    pending = st.session_state.get("pending_voice")
    if pending:
        st.markdown("#### Please confirm before saving")
        st.write(f"Customer: **{pending['customer']}**")
        st.write(f"Amount: **₹{pending['amount']:.2f}**")
        st.write(f"Transaction: **{pending['kind'].title()}**")
        if st.button("Confirm and save transaction", type="primary"):
            add_transaction(pending["customer"], pending["amount"], pending["kind"])
            response = (f"Recorded {pending['kind']} of {pending['amount']:.0f} rupees "
                        f"for {pending['customer']}.")
            st.success(response)
            speak(response, tts_codes[language_label])
            del st.session_state["pending_voice"]
            st.rerun()

with tab_manual:
    st.subheader("Add a transaction manually")
    with st.form("manual_transaction"):
        customer_name = st.text_input("Customer name")
        amount = st.number_input("Amount (₹)", min_value=1.0, step=10.0)
        kind_label = st.radio("Transaction type", ["Credit (customer owes shop)", "Payment (customer paid)"])
        submitted = st.form_submit_button("Save transaction", type="primary")
        if submitted:
            if not customer_name.strip():
                st.error("Please enter a customer name.")
            else:
                kind = "credit" if kind_label.startswith("Credit") else "payment"
                add_transaction(customer_name.strip(), amount, kind)
                st.success("Transaction saved successfully.")
                st.rerun()

with tab_customers:
    st.subheader("Customer balances")
    customers = get_customers()
    if customers:
        st.dataframe(
            [{"Customer": row["name"], "Pending balance (₹)": f"{row['balance']:.2f}"} for row in customers],
            use_container_width=True, hide_index=True
        )
        selected = st.selectbox("Check one customer's balance", [row["name"] for row in customers])
        st.metric(f"{selected}'s pending balance", f"₹{get_balance(selected):.2f}")
    else:
        st.write("No customers yet. Add your first transaction using the voice notebook or manual entry.")

with tab_history:
    st.subheader("Recent transactions")
    transactions = get_transactions()
    if transactions:
        st.dataframe(transactions, use_container_width=True, hide_index=True)
    else:
        st.write("No transactions recorded yet.")

st.divider()
st.caption("Gurthupettu is a prototype. Use sample data for demonstrations; do not enter sensitive customer information.")
