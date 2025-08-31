import nltk

def main():
    try:
        nltk.data.find('tokenizers/punkt')
        print('punkt already present')
    except LookupError:
        print('downloading punkt...')
        nltk.download('punkt')

if __name__ == "__main__":
    main()

