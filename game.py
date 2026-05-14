import random
import streamlit as st

st.title("🔢 The Number Guessing Game")
st.write("I am thinking of a number between 1 and 100. Can you guess it?")

# Initialize the secret number and score in Streamlit's persistent memory
if "secret_number" not in st.session_state:
    st.session_state.secret_number = random.randint(1, 100)
    st.session_state.attempts = 0

# Game input widget
guess = st.number_input("Enter your guess:", min_value=1, max_value=100, step=1)

# Game logic execution
if st.button("Check Guess"):
    st.session_state.attempts += 1
    
    if guess < st.session_state.secret_number:
        st.warning("Too low! Try a higher number.")
    elif guess > st.session_state.secret_number:
        st.warning("Too high! Try a lower number.")
    else:
        st.success(f"🎉 Correct! You found it in {st.session_state.attempts} attempts.")
        
        # Reset button to restart the game
        if st.button("Play Again"):
            del st.session_state.secret_number
            del st.session_state.attempts
            st.rerun()
