# センサー基板・電源分岐基板 KiCad / JLCPCB ガーバー生成スクリプト

**JLCPCB 発注仕様・はんだ付け・1 枚ごとの机上テスト・電源分岐基板の使い方・49 マス配線表は [本番盤の製作ガイド](../../docs/board/build-guide.md) に集約しています。**

- 設計仕様: [センサー基板・電源分岐基板の設計](../../docs/plans/2026-12-06_pcb-design.md)
- 全体進捗・買い物リスト: [ロードマップ](../../docs/board/roadmap.md)

## 生成ファイル一覧

| 場所 | 中身 |
|---|---|
| `jlcpcb/sensor_row_jlcpcb.zip` | JLCPCB 発注用 ZIP（センサー基板 `292.0 × 33.0 mm`、2 層 FR-4 1.6 mm） |
| `jlcpcb/power_dist_jlcpcb.zip` | JLCPCB 発注用 ZIP（電源分岐基板 `65.0 × 52.0 mm`、2 層 FR-4 1.6 mm） |
| `sensor_row/`, `power_dist/` | KiCad 10 プロジェクト一式（ローカルライブラリ同梱、DRC・ERC 0 違反） |
| `preview/*.svg` | 確認用 SVG（`sensor_row.svg`, `sensor_cell_detail.svg`, `power_dist.svg`） |

## 再生成・検証コマンド

`hardware/board/dims.py` の寸法から自動生成しているため、寸法を変えた場合は次を実行します。

```bash
python hardware/pcb/make_pcb.py
python -m pytest hardware/pcb -q
```
