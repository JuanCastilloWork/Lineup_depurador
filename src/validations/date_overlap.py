
import pandas as pd
from dataclasses import dataclass
from excel import layots


@dataclass
class OverlapConflict:
    vessel: str
    row_a: int
    row_b: int
    sheet_a: str
    sheet_b: str
    interval_a: tuple[int, int]
    interval_b: tuple[int, int]
    row_a_data: dict
    row_b_data: dict


def check_overlaps(
    df: pd.DataFrame,
    row_offset: int = 0,
) -> list[OverlapConflict]:
    conflicts = []
    vessel_col = layots.Columns.VESSEL
    ata_col    = layots.Columns.DATE_OF_ARRIVAL
    etc_col    = layots.Columns.ETC
    op_col     = layots.Columns.OPERATION
    start_col  = '_DATE_OF_ARRIVAL_ORD'
    end_col    = '_ETC_ORD'
    sheet_col  = 'PORT'
    df_idx     = '_IDX'

    far_future = (pd.Timestamp.now().normalize() + pd.DateOffset(years=5)).toordinal() * 2 + 1
    work_df = df[[vessel_col, ata_col, etc_col, start_col, end_col, sheet_col, df_idx, op_col]].copy()
    work_df['_end'] = work_df[end_col].fillna(far_future)

    for vessel, group in work_df.groupby(vessel_col, dropna=False):
        valid = group.dropna(subset=[start_col]).sort_values(start_col)
        if len(valid) < 2:
            continue

        rows = valid.reset_index(drop=True)
        prev = rows.iloc[0]

        for i in range(1, len(rows)):
            curr = rows.iloc[i]

            prev_start = prev[start_col]
            prev_end   = prev['_end']
            curr_start = curr[start_col]
            curr_end   = curr['_end']

            # Skip identical intervals (from second implementation)
            if prev_start == curr_start and prev_end == curr_end:
                continue

            # No overlap → advance prev and continue
            if curr_start >= prev_end:
                prev = curr
                continue

            # There IS an overlap — check operation types
            prev_op = prev[op_col]
            curr_op  = curr[op_col]

            same_type    = prev_op == curr_op
            missing_type = pd.isna(prev_op) or pd.isna(curr_op)

            # Only emit a conflict when operations are the same or one is missing
            if same_type or missing_type:
                conflicts.append(OverlapConflict(
                    vessel=vessel,
                    row_a=prev[df_idx] + row_offset,
                    row_b=curr[df_idx] + row_offset,
                    sheet_a=prev[sheet_col],
                    sheet_b=curr[sheet_col],
                    interval_a=(prev[start_col], prev[end_col]),
                    interval_b=(curr[start_col], curr[end_col]),
                    row_a_data={ata_col: prev[ata_col], etc_col: prev[etc_col], op_col: prev[op_col]},
                    row_b_data={ata_col: curr[ata_col], etc_col: curr[etc_col], op_col: curr[op_col]},
                ))

            # Advance prev to whichever interval ends later (from second implementation)
            if curr_end > prev_end:
                prev = curr

    return conflicts
