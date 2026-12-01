from model_factory import generate

models = {
    "Gemini": "gemini-3.1-flash-lite",
    "Groq": "allam-2-7b"
}

for provider, model in models.items():

    print(f"\nTesting {provider}...")

    try:

        response = generate(
            provider,
            model,
            "Reply with the word SUCCESS."
        )

        print("API connection successful")
        print("Response:", response)

    except Exception as error:

        print("API connection failed")
        print("Reason:", error)