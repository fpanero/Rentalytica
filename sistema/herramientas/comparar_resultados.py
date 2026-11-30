"""Compara un CSV generado por tu sistema con el CSV esperado.

Uso:
    python comparar_resultados.py esperado.csv mi_resultado.csv

- Empareja filas por la primera columna clave que exista en ambos ficheros
  (propietario_id o piso_id) y por 'mes' si existe.
- Compara todas las columnas numéricas comunes con una tolerancia de 0,05 €.
- Las columnas que no existan en tu fichero se ignoran (avisa de cuáles son).
"""
import sys
import pandas as pd

TOL = 0.05


def main(exp_path, got_path):
    exp = pd.read_csv(exp_path)
    got = pd.read_csv(got_path)
    keys = [k for k in ("propietario_id", "piso_id") if k in exp.columns and k in got.columns]
    if not keys:
        sys.exit("No hay columna clave común (propietario_id o piso_id).")
    keys = keys[:1] + (["mes"] if "mes" in exp.columns and "mes" in got.columns else [])
    num = [c for c in exp.select_dtypes("number").columns if c in got.columns and c not in keys]
    missing = [c for c in exp.columns if c not in got.columns]
    if missing:
        print("Columnas esperadas que no están en tu fichero (no se comparan):", ", ".join(missing))
    m = exp.merge(got, on=keys, how="outer", suffixes=("_esperado", "_tuyo"), indicator=True)
    errores = 0
    for _, r in m.iterrows():
        k = " / ".join(str(r[x]) for x in keys)
        if r["_merge"] != "both":
            print(f"[FALTA] {k}: solo aparece en {'esperado' if r['_merge'] == 'left_only' else 'tu fichero'}")
            errores += 1
            continue
        for c in num:
            a, b = r[f"{c}_esperado"], r[f"{c}_tuyo"]
            if pd.isna(a) and pd.isna(b):
                continue
            if pd.isna(a) or pd.isna(b) or abs(float(a) - float(b)) > TOL:
                print(f"[DIFERENCIA] {k} · {c}: esperado {a} · tuyo {b}")
                errores += 1
    print("\nTodo cuadra." if errores == 0 else f"\n{errores} diferencias.")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
