# 盤全体 CAD・STL・レーザーデータ生成スクリプト

**製作手順・合板カット表・3D 印刷個数・台の取付位置・ねじ一覧は [本番盤の製作ガイド](../../docs/board/build-guide.md) に集約しています。**

- 設計仕様: [盤全体の設計](../../docs/plans/2026-12-06_board-design.md) / `docs/plans/2026-12-06_board-parts-plan.md`
- 全体進捗・買い物リスト: [ロードマップ](../../docs/board/roadmap.md)

## 生成・テストコマンド

`dims.py` が寸法、`parts.py` が部品形状、`assembly.py` が組立位置、`make_board.py` が `stl/` と `laser/` を生成します。寸法を変えた場合は次を実行して再生成・検証します。

```bash
pip install manifold3d trimesh numpy scipy fonttools rtree
python hardware/board/make_board.py
python -m pytest hardware/board -q
```
