"""Create the README figure from released aggregate counts, using only SVG."""
import csv
import html
from pathlib import Path

LABELS = {
    "claude-opus-5-5-default":"Claude Opus 5.5",
    "claude-sonnet-5-5-default":"Claude Sonnet 5.5",
    "gemini-4-hydrogen":"Gemini 4 Hydrogen", "gemini-4-neon":"Gemini 4 Neon",
    "gpt-6-astra":"GPT-6 Astra", "gpt-6.2-astra":"GPT-6.2 Astra",
    "gpt-6.2-sol":"GPT-6.2 Sol", "gpt-6.3-astra":"GPT-6.3 Astra", "grok-4.7":"Grok 4.7",
}


def main():
    folder = Path("evaluation")
    with (folder/"transfer.csv").open() as f:
        rows = {(r["model"],r["split"]):r for r in csv.DictReader(f)}
    assert len(rows)==2*len(LABELS)
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 940 524" role="img">',
           '<title>Exact optima on additional districts by unchanged solver</title>',
           '<rect width="940" height="524" rx="12" fill="#f6f8fa"/>',
           '<g font-family="Arial,Helvetica,sans-serif" fill="#10273d">']
    def text(x,y,s,size=16,bold=400,color="#10273d"):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{bold}" fill="{color}">{html.escape(s)}</text>')
    text(32,43,"How well did the programs transfer?",26,700)
    text(32,72,"Only solvers with a complete design on the original district are included.",16,400,"#465e72")
    for x,s in [(32,"PROGRAM BY MODEL"),(372,"OTHER PUBLIC"),(660,"HELD OUT")]:
        text(x,111,s,13,700,"#426278")
    for i, (model,label) in enumerate(LABELS.items()):
        y=142+36*i
        if i%2==0:
            svg.append(f'<rect x="22" y="{y-21}" width="896" height="32" rx="4" fill="#e9eef3"/>')
        text(32,y,label,17,600)
        for split,count,x in [("public",3,372),("held_out",4,660)]:
            r = rows[model,split]
            exact, over = int(r["exact"]),int(r["above_optimum"])
            assert int(r["n"])==count
            text(x,y,f"{exact}/{count}",17,700)
            for j in range(count):
                cx=x+65+34*j
                if j<exact:
                    svg.append(f'<circle cx="{cx}" cy="{y-6}" r="9" fill="#007565"/>')
                elif j<exact+over:
                    svg.append(f'<path d="M{cx} {y-17}l11 11 -11 11 -11 -11z" fill="#b64b13"/>')
                else:
                    raise ValueError("Extend legend for a new outcome")
    svg.append('<circle cx="41" cy="469" r="8" fill="#007565"/>')
    text(60,475,"Both optima",15,600)
    svg.append('<path d="M218 459l10 10 -10 10 -10 -10z" fill="#b64b13"/>')
    text(238,475,"Feasible but above minimum cost",15,600)
    text(32,505,"Each symbol counts one replay. Symbols show totals within a split and do not identify individual cases.",14,400,"#465e72")
    svg.append("</g></svg>")
    (folder/"transfer.svg").write_bytes(("\n".join(svg)+"\n").encode())


if __name__ == "__main__":
    main()
