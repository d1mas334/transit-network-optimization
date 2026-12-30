from pathlib import Path
import requests, hashlib
url = 'https://raw.githubusercontent.com/RenatoArbex/TransitNetworkDesign/d673ab1ae1d61c104a2bcb99224c37ad2cefa8f6/Mumford/Mumford1/'
checks = {
    'mumford1_demand.txt': '9b7f4a8f2bbdb2b31b0979458673901d0b69a2ccd4a9fbd4443b0a755c819644',
    'mumford1_links.txt': '48c806a038233ecbfe0f1a25558572810c9e9ba128a2b68d9689774d1204630e',
    'mumford1_nodes.txt': '814389020d518cbb5075b7596e4fe21eb876b221dfab812e631edc9107528f8d',
}
for name, expected in checks.items():
    f = Path(name)
    if not f.exists():
        r = requests.get(url + name, timeout=90)
        r.raise_for_status()
        assert hashlib.sha256(r.content).hexdigest() == expected
        f.write_bytes(r.content)
    assert hashlib.sha256(f.read_bytes()).hexdigest() == expected
