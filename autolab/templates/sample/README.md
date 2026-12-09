# {{title}}

The product, built on the lab's platform: a public page, sign-up, the app and a pay link, with every visit,
sign-up, use and pay click logged to data/events.jsonl. This one comes from Autolab's offline template, not from a
model.

    PORT=8080 python -E -s -B -m app.platform
    python -m unittest discover -s tests -t .

PAY_URL sets where the pay button goes (your own payment link); without it, a pay click is counted and the person is
told payments open soon.
