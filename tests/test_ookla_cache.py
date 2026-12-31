import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import Polygon, box

from geowrangler.datasets import ookla
from geowrangler.grids import BingTileGridGenerator


@pytest.mark.parametrize("change", ["shape", "crs"])
@pytest.mark.parametrize("cache", ["processed", "memory", "disk"])
def test_ookla_cache_same_bounds(tmp_path, mocker, change, cache):
    square = gpd.GeoDataFrame(geometry=[box(1, 1, 1.03, 1.03)], crs=4326)
    if change == "shape":
        triangle = Polygon([(1, 1), (1.03, 1), (1, 1.03)])
        other = gpd.GeoDataFrame(geometry=[triangle], crs=4326)
    else:
        other = square.set_crs(3857, allow_override=True)
    assert (square.total_bounds == other.total_bounds).all()

    grid = BingTileGridGenerator(ookla.OOKLA_QUADKEY_LEVEL)
    first, second = (grid.generate_grid(aoi) for aoi in (square, other))
    assert set(first.quadkey) != set(second.quadkey)
    tiles = pd.concat([first, second.to_crs(4326)]).drop_duplicates("quadkey")
    raw = tmp_path / "raw"
    raw.mkdir()
    pd.DataFrame(
        dict(quadkey=tiles.quadkey, tile=tiles.geometry.to_wkt(), tests=1)
    ).to_parquet(raw / "quarter.parquet")
    download = mocker.patch.object(ookla, "download_ookla_year_data", return_value=raw)
    mocker.patch.object(
        ookla, "lookup_ookla_file", return_value=ookla.OoklaFile("fixed", "2019", "1")
    )

    def load(manager, aoi):
        if cache == "processed":
            data = manager.load_type_year_data(aoi, "fixed", "2019")
        else:
            data = manager.aggregate_ookla_features(
                aoi, "fixed", "2019", aggregations={"count": ("tests", "sum")}
            )
        return set(data.quadkey.astype(str))

    manager = ookla.OoklaDataManager(tmp_path)
    assert load(manager, square) == set(first.quadkey)
    if cache == "disk":
        manager = ookla.OoklaDataManager(tmp_path)
    read = mocker.spy(manager, "load_type_year_data")
    assert load(manager, square.copy()) == set(first.quadkey)
    assert read.call_count == int(cache == "processed")
    assert download.call_count == 1
    assert load(manager, other) == set(second.quadkey)
    assert download.call_count == 2


def test_ookla_cache_parameters():
    aoi = gpd.GeoDataFrame(geometry=[box(1, 1, 2, 2)], crs=4326)
    keys = {
        ookla.compute_datakey(aoi, "fixed", "2019", False),
        ookla.compute_datakey(aoi, "mobile", "2019", False),
        ookla.compute_datakey(aoi, "fixed", "2020", False),
        ookla.compute_datakey(aoi, "fixed", "2019", True),
    }
    assert len(keys) == 4
