# Wave 4 internode potential reproduction handoff

The isolated reproduction on `sp/w4-reproduction` starts from `c80076c`. Project 1 baseline acceptance is `2f9c2cf`. The outputs are the [scientific note](../science/W4_POTENTIAL_REPRODUCTION.md), [Python checker](../../research/wave4/potential_reproduction.py), [reference fixture](../../research/wave4/potential_reference.json), and this handoff. The handoff accompanies the same commit as the other three files.

## Source checks

I compared the physical p. 8 page image already held in the local dossier with fresh layout extraction and read p. 5, pp. 9–11 and p. 19 and the matching extraction and dossier. The accepted and manifest-named PDFs have identical SHA-256 `399addf05fd1d4e397ef2dae79ee855d8036af880df0250a5afa0a7f34cb4656`. The accepted PDF has zero embedded files. No matching supplementary tables or paired observations were verified in the reviewed local sources. The archive was left inert.

```powershell
Set-Location 'E:/Paradicsom_fejlődés'
Get-FileHash -Algorithm SHA256 -LiteralPath 'literature/addendum-2/accepted/A2-008.pdf'
Get-ChildItem 'literature/addendum-2/pdf/A2-008*' | Get-FileHash -Algorithm SHA256
pdftotext -layout -enc UTF-8 -f 5 -l 5 'literature/addendum-2/accepted/A2-008.pdf' -
pdftotext -layout -enc UTF-8 -f 8 -l 11 'literature/addendum-2/accepted/A2-008.pdf' -
pdftotext -layout -enc UTF-8 -f 19 -l 19 'literature/addendum-2/accepted/A2-008.pdf' -
pdfdetach -list 'literature/addendum-2/accepted/A2-008.pdf'
```

## Verification

The following command ran with the PowerShell profile disabled and Python 3.12.6. It exited 0.

```powershell
Set-Location 'E:/cropsim_wt/sp-w4-reproduction'
. './scripts/process_errors.ps1'
& 'E:/Paradicsom_fejlődés/.venv/Scripts/python.exe' -B 'E:/cropsim_wt/sp-w4-reproduction/research/wave4/potential_reproduction.py'
```

```text
A2-008 Eq. 12 verified on 4105 thermal-age grid points.
Peak potential slope: 0.579149505222 mg structural DM per degree-day.
Largest centered-slope error: 3.956e-10 mg per degree-day.
Verified 9 mass/slope pairs, 5 intervals, 4 unavailable intervals, and rejection of 3 nonfinite ages.
```

Independent Decimal calculation used to record the fixture values. This reproduces the numerical input/output without loading the checker.

```powershell
@'
from decimal import Decimal as D, localcontext

with localcontext() as ctx:
    ctx.prec = 60

    def mass(age):
        x = D(age) / 513
        return 203 * (14 - 9*x) / 5 * ctx.power(x**9, D(1)/5)

    def slope(age):
        x = D(age) / 513
        return D(203 * 126) / (513 * 25) * (1 - x) * ctx.power(x**4, D(1)/5)

    for age in [0, 100, 227, 228, 229, 240, 350, 512, 513]:
        print(age, format(mass(age), '.16g'), format(slope(age), '.16g'))
    for start, finish in [(0, 513), (228, 228), (228, 229), (228, 240), (512, 513)]:
        print(start, finish, format(mass(finish) - mass(start), '.16g'))
'@ | & 'E:/Paradicsom_fejlődés/.venv/Scripts/python.exe' -B -
```

## Scientific boundary

The cited inputs describe a Twiggy Red potential curve from a rank 6 main-stem fit at 35 plants m⁻². The fixture checks the equation's arithmetic and uses one-sided slope limits at the two in-domain endpoints. It rejects outside-domain ages and treats increments as mass differences between explicit thermal ages. Numerical allometry awaits group-specific coefficients, exact rank/dimension mapping, and same-organ paired reference measurements. The original growth-fit input series is needed for empirical reproduction. A higher-effort scientific review would be needed before proposing a daily thermal-step interpretation or clearing an adoption gate. The source and allocation profile remains held and reduced S serves as the production comparator.
