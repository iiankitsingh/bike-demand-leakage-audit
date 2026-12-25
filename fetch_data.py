"""Optional reproducible fetch from the original UCI provider; validate pinned bytes."""
import hashlib
import io
import pathlib
import urllib.request
import zipfile

URL="https://archive.ics.uci.edu/static/public/275/bike%2Bsharing%2Bdataset.zip"
ZIP_SHA="b70182d0d0508e9abbb79306ce5c0cec34869000f8220175ac83d11dbe845401"
CSV_SHA="e03de4ee4ef4dc376ac6e04bf829673c6269e8eba5c60fa121640fa2f829504f"
DATA_PATH=pathlib.Path(__file__).resolve().parent/"data"/"hour.csv"

def verify_bytes(data,expected):
    actual=hashlib.sha256(data).hexdigest()
    if actual != expected:
        raise ValueError(f"SHA-256 differs: expected {expected}, got {actual}")
    return data

def main():
    # A changed upstream archive must be independently reviewed, not accepted silently.
    with urllib.request.urlopen(URL, timeout=60) as response:
        raw=response.read(2_000_000)
    verify_bytes(raw,ZIP_SHA)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        hourly=verify_bytes(archive.read("hour.csv"),CSV_SHA)
    DATA_PATH.parent.mkdir(exist_ok=True)
    DATA_PATH.write_bytes(hourly)
    print(f"Verified original data: {DATA_PATH.name}; SHA-256 {CSV_SHA}")

if __name__=="__main__":
    main()
