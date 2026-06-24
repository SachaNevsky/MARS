import numpy as np
import pandas as pd
import os, json, re, math
from scipy.signal import butter, filtfilt
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation


def _kabsch(A, B):
    """
    Compute rotation R that best maps A -> B (both kx3, centered).
    Returns R (3x3). Assumes k >= 3 and rank OK.
    """
    H = A.T @ B
    U, _, Vt = np.linalg.svd(H)
    R = Vt.T @ U.T
    # Ensure a proper rotation (det = +1)
    if np.linalg.det(R) < 0:
        Vt[-1, :] *= -1
        R = Vt.T @ U.T
    return R


def filter_by_task_hand(marker_lib, marker_idx, segment_lib, task_hand):
    """
    Returns (marker_lib_task, segment_lib_task) filtered for the given task_hand.
    task_hand: "left" -> remove all RIGHT arm stuff
               "right" -> remove all LEFT arm stuff
               anything else -> return originals unchanged
    """
    if not isinstance(task_hand, str):
        return list(marker_lib), dict(segment_lib)

    hand = task_hand.lower().strip()
    if hand not in ("left", "right"):
        return list(marker_lib), dict(segment_lib)

    # Decide which segments to drop based on the task hand
    drop_segments = ["RUPA", "RFA", "RHand"] if hand == "left" else ["LUPA", "LFA", "LHand"]

    # Collect markers to drop = union of markers in those segments

    drop_markers = set()
    for i in range(len(drop_segments)):
        seg = drop_segments[i]
        if seg in segment_lib:
            for j in range(len(segment_lib[seg])):
                drop_markers.add(segment_lib[seg][j])

    marker_lib_task = []
    marker_idx_task = []
    for i in range(len(marker_lib)):
        if marker_lib[i] not in drop_markers:
            marker_lib_task.append(marker_lib[i])
            marker_idx_task.append(marker_idx[i])

    segment_lib_task = {}
    for k in segment_lib:
        if k not in drop_segments:
            segment_lib_task[k] = list(segment_lib[k])

    return marker_lib_task, marker_idx_task, segment_lib_task


def safe_marker_mean(marker_data):
    """Compute the mean over valid (non-NaN) rows for a marker."""
    valid_rows = ~np.isnan(marker_data).any(axis=1)
    if np.any(valid_rows):
        return marker_data[valid_rows].mean(axis=0)
    else:
        raise ValueError("No valid data available for marker.")


def reconstruct_virtual_marker(
    static_pos_data_lib,
    dynamic_pos_data_lib,
    segment_lib,
    segment_name,
    target_marker
):
    """
    Reconstruct a virtual marker (e.g., elbow joint center) from a static offset and
    dynamic marker positions using rigid-body assumption.

    Parameters:
    - static_pos_data_lib: dict containing 3D marker arrays from the static trial.
                           Format: static_pos_data_lib["RUPA"]["RMidElb"] = (n_frames, 3)
    - dynamic_pos_data_lib: dict containing 3D marker arrays from the dynamic trial.
    - segment_lib: dict mapping segment names to their marker names.
                   Example: segment_lib["RUPA"] = ["RSho", "RLatElb", "RMidElb", "RUPA"]
    - segment_name: str, e.g., "RUPA" or "LUPA"
    - target_marker: str, marker name to reconstruct, e.g., "RMidElb"

    Returns:
    - estimated_marker: (n_frames, 3) numpy array of reconstructed marker positions
    """

    segment_markers = segment_lib[segment_name]
    other_markers = [m for m in segment_markers if m != target_marker]

    static_markers = static_pos_data_lib[segment_name]
    dynamic_markers = dynamic_pos_data_lib[segment_name]

    # --- Static frame reference: use average of all static frames
    ref_markers_static = np.stack([
        safe_marker_mean(static_markers[m]) for m in other_markers
    ])
    ref_centroid_static = ref_markers_static.mean(axis=0)
    target_marker_static = safe_marker_mean(static_markers[target_marker])
    marker_offset = target_marker_static - ref_centroid_static

    # --- Dynamic trial ---
    n_frames = dynamic_markers[other_markers[0]].shape[0]
    ref_markers_dynamic = [dynamic_markers[m] for m in other_markers]
    estimated_marker = np.zeros((n_frames, 3))

    for frame in range(n_frames):
        ref_positions = np.stack([m[frame] for m in ref_markers_dynamic])
        ref_centroid_dynamic = ref_positions.mean(axis=0)

        A = ref_markers_static - ref_centroid_static
        B = ref_positions - ref_centroid_dynamic
        H = A.T @ B
        U, _, Vt = np.linalg.svd(H)
        R = Vt.T @ U.T
        if np.linalg.det(R) < 0:
            Vt[-1, :] *= -1
            R = Vt.T @ U.T

        est_position = R @ marker_offset + ref_centroid_dynamic
        estimated_marker[frame] = est_position

    return estimated_marker


def matrix_to_lib(marker_data, marker_lib, marker_idx, segment_lib):

    if not isinstance(marker_data, np.ndarray):
        pos_data = marker_data.to_numpy()
    else:
        pos_data = marker_data

    # ----------------------------------------
    # Map markers to their corresponding (x, y, z) columns
    # ----------------------------------------
    marker_data_dict = {}
    for i in range(min(len(marker_lib), len(marker_idx))):
        name = marker_lib[i]
        s, e = marker_idx[i]  # [start, end) column indices
        if (pos_data is not None) and np.asarray(pos_data).ndim == 1:
            marker_data_dict[name] = pos_data[s:e]
        else:
            marker_data_dict[name] = pos_data[:, s:e]

    marker_data_lib = {}

    for segment, markers in segment_lib.items():
        marker_data_lib[segment] = {}
        for marker in markers:
            marker_data_lib[segment][marker] = marker_data_dict.get(marker, np.full((3,), np.nan))

    return marker_data_lib


def extract_marker_data(marker_data_file):
    marker_data = pd.read_csv(os.path.join(marker_data_file), sep='\t', header=None)
    # ----------------------------------------
    # Identify cell containing 'LASI'
    # ----------------------------------------
    mask = marker_data.astype(str).apply(lambda col: col.str.contains('LASI', na=False))
    matches = mask.stack()
    matches = matches[matches].index

    if matches.empty:
        mask = marker_data.astype(str).apply(lambda col: col.str.contains('Pelvis1', na=False))
        matches = mask.stack()
        matches = matches[matches].index

    # ----------------------------------------
    # Extract and clean positional data
    # ----------------------------------------
    start_row = matches[0][0] + 3
    start_col = matches[0][1]

    # Get column of strings (CSV in a single column)
    column_data = marker_data.iloc[start_row:, start_col].astype(str)

    # Split comma-separated string into columns
    data_matrix = column_data.str.split(',', expand=True)

    # Remove first two columns (likely frame/time info)
    data_matrix_cleaned = data_matrix.iloc[:, 2:]

    # Convert to numeric (invalid strings become NaN)
    marker_data = data_matrix_cleaned.apply(pd.to_numeric, errors='coerce')

    return marker_data


def get_nan_sections(data):
    # A row is considered NaN if all its values are NaN
    nan_rows = np.isnan(data).all(axis=1)

    # Identify start and end indices of consecutive NaN sections
    sections = []
    in_section = False
    start_idx = 0

    for i, is_nan in enumerate(nan_rows):
        if is_nan and not in_section:
            in_section = True
            start_idx = i
        elif not is_nan and in_section:
            in_section = False
            sections.append((start_idx, i - 1))

    # If the last rows are NaN, close the last section
    if in_section:
        sections.append((start_idx, len(nan_rows) - 1))

    return [(start, end, end - start + 1) for start, end in sections]


def linear_interpolate_marker(marker_data):
    # Note that this functions won't work if there is missing data at the start of end of the recording

    # marker_data: shape (N, 3), where each row is [x, y, z]

    interpolated = marker_data.copy()

    for axis in range(3):  # Loop over x, y, z
        data = marker_data[:, axis]
        nans = np.isnan(data)

        if np.any(nans):
            # Indices of valid (non-NaN) data
            valid_idx = np.where(~nans)[0]
            valid_data = data[~nans]

            # Interpolate over the NaNs
            interpolated[:, axis] = np.interp(
                x=np.arange(len(data)),  # all indices
                xp=valid_idx,  # known indices
                fp=valid_data  # known values
            )

    return interpolated


def unit_vector(vec):
    norms = np.linalg.norm(vec, axis=1, keepdims=True)
    unit_vec = vec / norms
    return unit_vec


def butterworth_filter(data, cutoff, fs, order):
    nyquist = 0.5 * fs
    normal_cutoff = cutoff / nyquist

    # Create Butterworth filter
    b, a = butter(order, normal_cutoff, btype='low', analog=False)

    # Apply the filter to each coordinate axis
    filtered_data = np.zeros_like(data)
    for i in range(data.shape[1]):  # X, Y, Z
        filtered_data[:, i] = filtfilt(b, a, data[:, i])

    return filtered_data


def extract_marker_pos_data(dynamic_data_path, static_data_path,
                            segment_lib, marker_lib, marker_idx, task_hand,
                            sample_hz, cutoff_hz):

    # Extract marker data from .csv
    dynamic_marker_data = extract_marker_data(dynamic_data_path)
    static_marker_data = extract_marker_data(static_data_path)

    static_marker_means = np.nanmean(static_marker_data, axis=0)

    marker_lib, marker_idx, segment_lib = filter_by_task_hand(marker_lib, marker_idx, segment_lib, task_hand)

    # Convert marker data to dict
    static_pos_data_lib = matrix_to_lib(static_marker_means, marker_lib, marker_idx, segment_lib)
    dynamic_pos_data_lib = matrix_to_lib(dynamic_marker_data, marker_lib, marker_idx, segment_lib)

    segments = list(dynamic_pos_data_lib.items())

    data_gaps = {}
    for i in range(len(segments)):
        segment_name, segment_data1 = segments[i]
        segment_data = list(segment_data1.items())

        for j in range(len(segment_data)):
            marker_name, data = segment_data[j]
            sections = get_nan_sections(data)

            if sections:  # Fill gap using linear interpolation for small gaps (CURRENTLY WON'T BE ABLE TO HANDLE CASES WHERE DATA IS MISSING FROM THE FIRST OR LAST FRAME)
                for start, end, length in sections:
                    for k in range(len(sections)):
                        if not sections[k][2] > 10:
                            data1 = linear_interpolate_marker(data[sections[k][0]-1:(sections[k][1]+2), :])
                            data[sections[k][0]-1:(sections[k][1]+2), :] = data1

            segments[i][1][marker_name] = data

            # Re-check if there are sections with nans (these ones will need generation from static calibration)
            marker_name, data = segment_data[j]
            sections = get_nan_sections(data)

            if sections:
                if segment_name not in data_gaps:
                    data_gaps[segment_name] = {}
                if marker_name not in data_gaps[segment_name]:
                    data_gaps[segment_name][marker_name] = {}
                data_gaps[segment_name][marker_name]["Sections"] = sections
                """
                print(f" {marker_name} in Segment {segment_name} has {len(sections)} NaN section(s):")

                for start, end, length in sections:
                    print(f"    From frame {start} to {end} (length: {length})")
                """

    if data_gaps:
        segments_w_gaps = list(data_gaps.items())
        for i in range(len(segments_w_gaps)):
            markers_w_gaps = list(segments_w_gaps[i][1].items())
            marker_names = []
            for j in range(len(markers_w_gaps)):
                marker_names.append(markers_w_gaps[j][0])  # get names of markers with missing data

            segment_markers = segment_lib[segments_w_gaps[i][0]]  # get names of markers with data
            not_missing_markers = [m for m in segment_markers if m not in marker_names]

            # Create vectors to estimate location of missing marker
            if len(not_missing_markers) > 2:
                static_markers = static_pos_data_lib[segments_w_gaps[i][0]]
                dynamic_markers = dynamic_pos_data_lib[segments_w_gaps[i][0]]

                ref_markers_static   = np.stack([static_markers[m][0] for m in not_missing_markers])  # Currently using just the one frame
                ref_markers_dyanamic = np.stack([dynamic_markers[m] for m in not_missing_markers])

                for k in range(len(marker_names)):
                    missing_marker_name = marker_names[k]
                    print(f" Marker positions generated for {missing_marker_name}")

                    ref_centroid_static = ref_markers_static.mean(axis=0)
                    missing_marker_offset = static_markers[missing_marker_name][0] - ref_centroid_static
                    segment_w_data_missing = dynamic_pos_data_lib[segments_w_gaps[i][0]][missing_marker_name]

                    est_marker_position = []
                    for frame in range(dynamic_marker_data.shape[0]): # Iterate over all frames
                        if np.isnan(segment_w_data_missing[frame]).any():  # Check if marker is missing at this frame
                            # Get known marker positions at this frame
                            ref_positions = []
                            for z in range(len(ref_markers_dyanamic)):
                                ref_positions.append(ref_markers_dyanamic[z][frame])

                            ref_positions = np.array(ref_positions)
                            # Calculate centroid of the known markers in this frame
                            ref_centroid_dynamic = ref_positions.mean(axis=0)

                            # Solve for rotation that maps static ref markers to current ref positions
                            # Kabsch algorithm
                            H = (ref_markers_static - ref_markers_static).T @ (ref_positions - ref_centroid_dynamic)
                            U, _, Vt = np.linalg.svd(H)
                            R = Vt.T @ U.T

                            # Handle reflection (ensure a proper rotation)
                            if np.linalg.det(R) < 0:
                                Vt[-1, :] *= -1
                                R = Vt.T @ U.T

                            # Reconstruct missing marker
                            est_marker_position1 = R @ missing_marker_offset + ref_centroid_dynamic
                            segment_w_data_missing[frame] = est_marker_position1

                    dynamic_pos_data_lib[segments_w_gaps[i][0]][missing_marker_name] = segment_w_data_missing.copy()

            else:
                print(f" Error for {segments_w_gaps[i][0]} Segment: Not enough markers to recreate missing data (2 or less)")

    """
    if task_hand == "right":
        # Create mid-elbow marker2
        # Right arm
        segment_name =  "RUPA"
        target_marker = "RMidElb"
        estimated_RMidElb = reconstruct_virtual_marker(
            static_pos_data_lib,
            dynamic_pos_data_lib,
            segment_lib,
            "RUPA",
            "RMidElb"
        )
        dynamic_pos_data_lib["RUPA"]["RMidElb"] = estimated_RMidElb

    else:
        # Left arm
        estimated_LMidElb = reconstruct_virtual_marker(
            static_pos_data_lib,
            dynamic_pos_data_lib,
            segment_lib,
            "LUPA",
            "LMidElb"
        )

        dynamic_pos_data_lib["LUPA"]["LMidElb"] = estimated_LMidElb
    """

    dynamic_pos_data_lib1 = list(dynamic_pos_data_lib.items())
    export_pos_data = {}
    for i in range(len(dynamic_pos_data_lib1)):
        for marker in dynamic_pos_data_lib1[i][1]:
            data = np.array(dynamic_pos_data_lib1[i][1][marker])  # Ensure it's a NumPy array

            if np.isnan(data).any():
                print(f" Error for {marker} Segment: Not enough data to filter")
            else:
                reordered1 = data[:, [0, 2, 1]]                   # Reorder columns so they represent y as the vertical axis
                reordered = linear_interpolate_marker(reordered1) # interpolates any gaps in data
                reordered_filt = butterworth_filter(reordered, cutoff_hz, sample_hz,4)
                export_pos_data[marker] = reordered_filt

    return export_pos_data


def extract_marker_pos_data_w_crop(dynamic_data_path, static_data_path,
                                   segment_lib, marker_lib, marker_idx,
                                   task_hand, start, end,
                                   sample_hz, cutoff_hz):

    # Extract marker data from .csv
    dynamic_marker_data = extract_marker_data(dynamic_data_path)
    static_marker_data = extract_marker_data(static_data_path)

    static_marker_means = np.nanmean(static_marker_data, axis=0)

    marker_lib, marker_idx, segment_lib = filter_by_task_hand(marker_lib, marker_idx, segment_lib, task_hand)

    # Convert marker data to dict
    static_pos_data_lib = matrix_to_lib(static_marker_means, marker_lib, marker_idx, segment_lib)
    dynamic_pos_data_lib = matrix_to_lib(dynamic_marker_data, marker_lib, marker_idx, segment_lib)

    segments = list(dynamic_pos_data_lib.items())

    data_gaps = {}
    for i in range(len(segments)):
        segment_name, segment_data1 = segments[i]
        segment_data = list(segment_data1.items())

        for j in range(len(segment_data)):
            marker_name, data = segment_data[j]
            sections = get_nan_sections(data)

            if sections:  # Fill gap using linear interpolation for small gaps (CURRENTLY WON'T BE ABLE TO HANDLE CASES WHERE DATA IS MISSING FROM THE FIRST OR LAST FRAME)
                for start, end, length in sections:
                    for k in range(len(sections)):
                        if not sections[k][2] > 10:
                            data1 = linear_interpolate_marker(data[sections[k][0]-1:(sections[k][1]+2), :])
                            data[sections[k][0]-1:(sections[k][1]+2), :] = data1

            segments[i][1][marker_name] = data

            # Re-check if there are sections with nans (these ones will need generation from static calibration)
            marker_name, data = segment_data[j]
            sections = get_nan_sections(data)

            if sections:
                if segment_name not in data_gaps:
                    data_gaps[segment_name] = {}
                if marker_name not in data_gaps[segment_name]:
                    data_gaps[segment_name][marker_name] = {}
                data_gaps[segment_name][marker_name]["Sections"] = sections
                """
                print(f" {marker_name} in Segment {segment_name} has {len(sections)} NaN section(s):")

                for start, end, length in sections:
                    print(f"    From frame {start} to {end} (length: {length})")
                """

    if data_gaps:
        segments_w_gaps = list(data_gaps.items())
        for i in range(len(segments_w_gaps)):
            markers_w_gaps = list(segments_w_gaps[i][1].items())
            marker_names = []
            for j in range(len(markers_w_gaps)):
                marker_names.append(markers_w_gaps[j][0])  # get names of markers with missing data

            segment_markers = segment_lib[segments_w_gaps[i][0]]  # get names of markers with data
            not_missing_markers = [m for m in segment_markers if m not in marker_names]

            # Create vectors to estimate location of missing marker
            if len(not_missing_markers) > 2:
                static_markers = static_pos_data_lib[segments_w_gaps[i][0]]
                dynamic_markers = dynamic_pos_data_lib[segments_w_gaps[i][0]]

                ref_markers_static   = np.stack([static_markers[m][0] for m in not_missing_markers])  # Currently using just the one frame
                ref_markers_dyanamic = np.stack([dynamic_markers[m] for m in not_missing_markers])

                for k in range(len(marker_names)):
                    missing_marker_name = marker_names[k]
                    print(f" Marker positions generated for {missing_marker_name}")

                    ref_centroid_static = ref_markers_static.mean(axis=0)
                    missing_marker_offset = static_markers[missing_marker_name][0] - ref_centroid_static
                    segment_w_data_missing = dynamic_pos_data_lib[segments_w_gaps[i][0]][missing_marker_name]

                    est_marker_position = []
                    for frame in range(dynamic_marker_data.shape[0]): # Iterate over all frames
                        if np.isnan(segment_w_data_missing[frame]).any():  # Check if marker is missing at this frame
                            # Get known marker positions at this frame
                            ref_positions = []
                            for z in range(len(ref_markers_dyanamic)):
                                ref_positions.append(ref_markers_dyanamic[z][frame])

                            ref_positions = np.array(ref_positions)
                            # Calculate centroid of the known markers in this frame
                            ref_centroid_dynamic = ref_positions.mean(axis=0)

                            # Solve for rotation that maps static ref markers to current ref positions
                            # Kabsch algorithm
                            H = (ref_markers_static - ref_markers_static).T @ (ref_positions - ref_centroid_dynamic)
                            U, _, Vt = np.linalg.svd(H)
                            R = Vt.T @ U.T

                            # Handle reflection (ensure a proper rotation)
                            if np.linalg.det(R) < 0:
                                Vt[-1, :] *= -1
                                R = Vt.T @ U.T

                            # Reconstruct missing marker
                            est_marker_position1 = R @ missing_marker_offset + ref_centroid_dynamic
                            segment_w_data_missing[frame] = est_marker_position1

                    dynamic_pos_data_lib[segments_w_gaps[i][0]][missing_marker_name] = segment_w_data_missing.copy()

            else:
                print(f" Error for {segments_w_gaps[i][0]} Segment: Not enough markers to recreate missing data (2 or less)")

    if task_hand == "right":
        # Create mid-elbow marker2
        # Right arm
        segment_name =  "RUPA"
        target_marker = "RMidElb"
        estimated_RMidElb = reconstruct_virtual_marker(
            static_pos_data_lib,
            dynamic_pos_data_lib,
            segment_lib,
            "RUPA",
            "RMidElb"
        )
        dynamic_pos_data_lib["RUPA"]["RMidElb"] = estimated_RMidElb

    else:
        # Left arm
        estimated_LMidElb = reconstruct_virtual_marker(
            static_pos_data_lib,
            dynamic_pos_data_lib,
            segment_lib,
            "LUPA",
            "LMidElb"
        )

        dynamic_pos_data_lib["LUPA"]["LMidElb"] = estimated_LMidElb

    dynamic_pos_data_lib1 = list(dynamic_pos_data_lib.items())
    export_pos_data = {}
    for i in range(len(dynamic_pos_data_lib1)):
        for marker in dynamic_pos_data_lib1[i][1]:
            data = np.array(dynamic_pos_data_lib1[i][1][marker])  # Ensure it's a NumPy array

            if np.isnan(data).any():
                print(f" Error for {marker} Segment: Not enough data to filter")
            else:
                reordered1 = data[:, [0, 2, 1]]                   # Reorder columns so they represent y as the vertical axis
                reordered = linear_interpolate_marker(reordered1) # interpolates any gaps in data
                reordered_filt = butterworth_filter(reordered, cutoff_hz, sample_hz,4)
                export_pos_data[marker] = reordered_filt

    return export_pos_data


def extract_marker_pos_data_w_crop_v2(dynamic_data_path, static_data_path,
                                      segment_lib, marker_lib, marker_idx,
                                      task_hand, start_idx, end_idx,
                                      sample_hz, cutoff_hz,
                                      interp_len):

    # Extract marker data from .csv
    dynamic_marker_data1 = extract_marker_data(dynamic_data_path)
    dynamic_marker_data = dynamic_marker_data1.iloc[start_idx:end_idx].copy()
    static_marker_data = extract_marker_data(static_data_path)

    static_marker_means = np.nanmean(static_marker_data, axis=0)

    marker_lib, marker_idx, segment_lib = filter_by_task_hand(marker_lib, marker_idx, segment_lib, task_hand)

    # Convert marker data to dict
    static_pos_data_lib = matrix_to_lib(static_marker_means, marker_lib, marker_idx, segment_lib)
    dynamic_pos_data_lib = matrix_to_lib(dynamic_marker_data, marker_lib, marker_idx, segment_lib)

    segments = list(dynamic_pos_data_lib.items())

    data_gaps = {}
    for i in range(len(segments)):
        segment_name, segment_data1 = segments[i]
        segment_data = list(segment_data1.items())

        for j in range(len(segment_data)):
            marker_name, data = segment_data[j]
            sections = get_nan_sections(data)

            if sections:  # Fill gap using linear interpolation for small gaps (CURRENTLY WON'T BE ABLE TO HANDLE CASES WHERE DATA IS MISSING FROM THE FIRST OR LAST FRAME)
                for start, end, length in sections:
                    for k in range(len(sections)):
                        if not sections[k][2] > interp_len:
                            data1 = linear_interpolate_marker(data[sections[k][0]-1:(sections[k][1]+2), :])
                            data[sections[k][0]-1:(sections[k][1]+2), :] = data1

            segments[i][1][marker_name] = data

            # Re-check if there are sections with nans (these ones will need generation from static calibration)
            marker_name, data = segment_data[j]
            sections = get_nan_sections(data)

            if sections:
                if segment_name not in data_gaps:
                    data_gaps[segment_name] = {}
                if marker_name not in data_gaps[segment_name]:
                    data_gaps[segment_name][marker_name] = {}
                data_gaps[segment_name][marker_name]["Sections"] = sections

    if data_gaps:
        segments_w_gaps = list(data_gaps.items())

        for i in range(len(segments_w_gaps)):
            seg_name = segments_w_gaps[i][0]
            # markers with gaps in this segment: list of (marker_name, info_dict)
            markers_w_gaps = list(segments_w_gaps[i][1].items())

            static_markers = static_pos_data_lib[seg_name]  # name -> (3,)
            dynamic_markers = dynamic_pos_data_lib[seg_name]  # name -> (T,3) expected
            segment_markers = segment_lib[seg_name]  # all marker names in this segment

            # sanity: all dynamic arrays are (T,3)
            for nm in segment_markers:
                arr = dynamic_markers[nm]
                if arr.ndim != 2 or arr.shape[1] != 3:
                    raise ValueError(f"{seg_name}:{nm} expected shape (T,3), got {arr.shape}")

            for j in range(len(markers_w_gaps)):
                missing_marker_name = markers_w_gaps[j][0]

                for s in range(len(markers_w_gaps[j][1]["Sections"])):
                    sections = markers_w_gaps[j][1]["Sections"][s]
                    miss_start_idx, miss_end_idx_inclusive = sections[0], sections[-2]
                    win = slice(miss_start_idx, miss_end_idx_inclusive + 1)  # inclusive end

                    # references = all other markers in the same segment
                    candidate_refs = [m for m in segment_markers if m != missing_marker_name]

                    # keep only refs that have complete data (no NaNs) across the whole window
                    good_refs = [m for m in candidate_refs
                                 if not np.isnan(dynamic_markers[m][win]).any()]

                    if len(good_refs) < 3:
                        print(f"Error for {seg_name}: not enough clean refs to recreate '{missing_marker_name}' "
                              f"({len(good_refs)} < 3) in frames {miss_start_idx}-{miss_end_idx_inclusive}")
                        continue

                    # pack static refs (M,3) and dynamic refs (list of (W,3))
                    A = np.stack([static_markers[m] for m in good_refs], axis=0)  # (M,3)
                    dyn_refs = [dynamic_markers[m][win] for m in good_refs]  # list of (W,3)

                    # precompute static centroid and offset for the target
                    A_mean = A.mean(axis=0)
                    s_missing = static_markers[missing_marker_name].reshape(3)  # (3,)
                    offset_static = s_missing - A_mean

                    # target dynamic array
                    dyn_target = dynamic_markers[missing_marker_name]  # (T,3)
                    W = dyn_refs[0].shape[0]  # window length

                    for f in range(W):
                        g = miss_start_idx + f

                        # only fill if target is missing at this frame
                        if not np.isnan(dyn_target[g]).any():
                            continue

                        # assemble dynamic refs for this frame: (M,3)
                        B = np.stack([dyn_refs[idx][f] for idx in range(len(dyn_refs))], axis=0)  # (M,3)

                        # center both sets
                        Ac = A - A_mean
                        B_mean = B.mean(axis=0)
                        Bc = B - B_mean

                        # rotation A->B via your Kabsch
                        R = _kabsch(Ac, Bc)  # expected to return 3x3 rotation

                        # rotate offset into dynamic frame + add dynamic centroid
                        est = (R @ offset_static) + B_mean
                        dyn_target[g] = est

                    # write back (optional; dict is by reference)
                    dynamic_pos_data_lib[seg_name][missing_marker_name] = dyn_target

    dynamic_pos_data_lib1 = list(dynamic_pos_data_lib.items())
    export_pos_data = {}
    for i in range(len(dynamic_pos_data_lib1)):
        for marker in dynamic_pos_data_lib1[i][1]:
            data = np.array(dynamic_pos_data_lib1[i][1][marker])  # Ensure it's a NumPy array

            if np.isnan(data).any():
                print(f" Error for {marker} Segment: Not enough data to filter")
            else:
                reordered1 = data[:, [0, 2, 1]]                   # Reorder columns so they represent y as the vertical axis
                reordered = linear_interpolate_marker(reordered1) # interpolates any gaps in data
                reordered_filt = butterworth_filter(reordered, cutoff_hz, sample_hz,4)
                export_pos_data[marker] = reordered_filt

    return export_pos_data



def extract_markerless_data(filepath, landmark_names, filter_settings):
    """
    Loads pose data from a JSON file and processes it to extract keypoint
    positions and scores for each landmark.

    Args:
        filepath (str): The path to the JSON file containing the pose data.

    Returns:
        tuple: A tuple containing two dictionaries:
               - pos_data (dict): key=landmark_name (str), value=NumPy array of [x, y] coords
                                  for that landmark across all frames.
               - pos_scores (dict): key=landmark_name (str), value=NumPy array of scores
                                    for that landmark across all frames.
               Returns (None, None) if the file cannot be loaded or processed.
    """

    # Initialize dictionaries to store results
    # We'll use temporary lists first, then convert to NumPy arrays
    temp_pos_data = {name: [] for name in landmark_names}
    temp_pos_scores = {name: [] for name in landmark_names}

    # Load data from the JSON file
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except FileNotFoundError:
        print(f"Error: The file '{filepath}' was not found. Please check the path.")
        #return None, None
    except json.JSONDecodeError:
        print(f"Error: Could not decode JSON from '{filepath}'. Ensure it's a valid JSON file.")
        #return None, None
    except Exception as e:
        print(f"An unexpected error occurred while loading the file: {e}")
        #return None, None

    # Process the loaded data
    if not isinstance(data, list):
        print(f"Error: Expected the root of the JSON data to be a list of frames, but got {type(data)}.")
        #return None, None

    for frame_data in data:
        if not isinstance(frame_data, dict) or 'keypoints' not in frame_data or 'scores' not in frame_data:
            print(f"Warning: Skipping malformed frame data: {frame_data}")
            continue

        keypoints_in_frame = frame_data['keypoints'][0]
        scores_in_frame = frame_data['scores'][0]

        # Ensure that keypoints and scores lists have at least 17 elements for COCO landmarks
        if len(keypoints_in_frame) < 17 or len(scores_in_frame) < 17:
            frame_idx = frame_data.get('frame_idx', 'N/A')
            print(f"Warning: Frame {frame_idx} has less than 17 keypoints/scores. Skipping this frame's processing for COCO landmarks.")
            continue

        # Iterate through the first 17 COCO landmarks
        for i, landmark_name in enumerate(landmark_names):
            # Append the [x, y] coordinates for the current landmark in the current frame
            temp_pos_data[landmark_name].append(keypoints_in_frame[i])

            # Append the score for the current landmark in the current frame
            temp_pos_scores[landmark_name].append(scores_in_frame[i])

    # Convert lists to NumPy arrays for easier manipulation and analysis
    pos_data = {name: np.array(temp_pos_data[name]) for name in landmark_names}
    pos_scores = {name: np.array(temp_pos_scores[name]) for name in landmark_names}

    # Apply filter if settings are provided
    if filter_settings:
        filtered_pos_data = {}
        for landmark_name, coords in pos_data.items():
            # Apply filter to each landmark's 2D coordinate array
            filtered_pos_data[landmark_name] = butterworth_filter(
                coords,
                filter_settings['cutoff'],
                filter_settings['fs'],
                filter_settings['order']
            )
        pos_data = filtered_pos_data

    return pos_data, pos_scores


def extract_markerless_data_list(filepath, landmark_names, filter_settings):
    """
    Loads pose data from a JSON file and processes it to extract keypoint
    positions and scores for each landmark.

    Args:
        filepath (str): The path to the JSON file containing the pose data.

    Returns:
        tuple: A tuple containing two dictionaries:
               - pos_data (dict): key=landmark_name (str), value=NumPy array of [x, y] coords
                                  for that landmark across all frames.
               - pos_scores (dict): key=landmark_name (str), value=NumPy array of scores
                                    for that landmark across all frames.
               Returns (None, None) if the file cannot be loaded or processed.
    """

    # Initialize dictionaries to store results
    # We'll use temporary lists first, then convert to NumPy arrays
    temp_pos_data = {name: [] for name in landmark_names}

    # Load data from the JSON file
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except FileNotFoundError:
        print(f"Error: The file '{filepath}' was not found. Please check the path.")
        #return None, None
    except json.JSONDecodeError:
        print(f"Error: Could not decode JSON from '{filepath}'. Ensure it's a valid JSON file.")
        #return None, None
    except Exception as e:
        print(f"An unexpected error occurred while loading the file: {e}")
        #return None, None

    # Process the loaded data
    if not isinstance(data, list):
        print(f"Error: Expected the root of the JSON data to be a list of frames, but got {type(data)}.")
        #return None, None

    for j in range(len(data)):
        keypoints_in_frame = data[j][0]

        # Iterate through the first 17 COCO landmarks
        for i, landmark_name in enumerate(landmark_names):
            # Append the [x, y] coordinates for the current landmark in the current frame
            temp_pos_data[landmark_name].append(keypoints_in_frame[i])

    # Convert lists to NumPy arrays for easier manipulation and analysis
    pos_data = {name: np.array(temp_pos_data[name]) for name in landmark_names}

    # Apply filter if settings are provided
    if filter_settings:
        filtered_pos_data = {}
        for i in range(len(pos_data)):
            # Apply filter to each landmark's 2D coordinate array
            filtered_pos_data[landmark_names[i]] = butterworth_filter(
                pos_data[landmark_names[i]],
                filter_settings['cutoff'],
                filter_settings['fs'],
                filter_settings['order']
            )
        pos_data = filtered_pos_data

    return pos_data


def create_xyz_matrix(x_axis, y_axis, z_axis):

    xyz_matrix = []

    for i in range(len(x_axis)):
        xyz_matrix.append(np.hstack((x_axis[i][:, np.newaxis], y_axis[i][:, np.newaxis], z_axis[i][:, np.newaxis])))

    return xyz_matrix


def create_joint_t_matrix(proximal_segment, distal_segment):
    joint_t_matrix = []

    for i in range(len(proximal_segment)):
        joint_t_matrix.append(np.dot(np.linalg.inv(proximal_segment[i]), distal_segment[i]))

    return joint_t_matrix


def calculate_euler_angles_zxy(t_matrix):
    euler_angles = []
    prev_angles = None  # For unwrapping

    for i in range(len(t_matrix)):
        z_euler_angle = math.degrees(math.atan2(-t_matrix[i][0, 1], t_matrix[i][1, 1]))  # flexion/extension
        x_euler_angle = math.degrees(math.asin(t_matrix[i][2, 1]))  # abduction/adduction
        y_euler_angle = math.degrees(math.atan2(-t_matrix[i][2, 0], t_matrix[i][2, 2]))  # internal/external rotation

        angles = np.array([z_euler_angle, x_euler_angle, y_euler_angle])

        if prev_angles is not None:
            # Unwrap angles to allow continuity beyond 360° range
            angles = np.unwrap(np.radians([prev_angles, angles]), axis=0)[1]
            angles = np.degrees(angles)

        prev_angles = angles
        euler_angles.append(angles)

    return euler_angles


def calculate_joint_euler_angles_zxy(proximal_segment, distal_segment):

    joint_t_matrix = create_joint_t_matrix(proximal_segment, distal_segment)
    joint_euler_angles = calculate_euler_angles_zxy(joint_t_matrix)

    return np.array(joint_euler_angles)


def animate_joint_coordinates(joint_coordinates):
    fig = plt.figure()
    ax = fig.add_subplot(111, projection='3d')

    # Set initial empty lines for each joint
    lines = [ax.plot([], [], [], marker='o', linestyle='')[0] for _ in joint_coordinates]

    # Determine global limits from all joint data
    all_data = np.concatenate(joint_coordinates, axis=0)
    x_min, x_max = np.nanmin(all_data[:, 0]), np.nanmax(all_data[:, 0])
    y_min, y_max = np.nanmin(all_data[:, 1]), np.nanmax(all_data[:, 1])
    z_min, z_max = np.nanmin(all_data[:, 2]), np.nanmax(all_data[:, 2])

    ax.set_xlim(x_min, x_max)
    ax.set_ylim(z_min, z_max)  # z is vertical in your data → becomes y in matplotlib
    ax.set_zlim(y_min, y_max)

    ax.set_xlabel("X (horizontal)")
    ax.set_ylabel("Z (horizontal)")
    ax.set_zlabel("Y (vertical)")

    # Update function for animation
    def update(frame):
        for i, joint in enumerate(joint_coordinates):
            if not np.isnan(joint[frame]).any():
                x, y, z = joint[frame]
                lines[i].set_data([x], [z])         # X and Z as horizontal plane
                lines[i].set_3d_properties([y])      # Y is vertical
        return lines

    ani = FuncAnimation(fig, update, frames=joint_coordinates[0].shape[0], interval=50)
    plt.show()

    return ani

"""
    # Create mid-elbow marker2
    static_markers = static_pos_data_lib["RUPA"]
    dynamic_markers = dynamic_pos_data_lib["RUPA"]

    segment_markers = segment_lib["RUPA"]  # get names of markers with data

    other_markers = [m for m in segment_markers if m != "RMidElb"]

    ref_markers_static = np.stack([static_markers[m].mean(axis=0) for m in other_markers])  # use data from whole static trial
    ref_markers_dyanamic = np.stack([dynamic_markers[m] for m in other_markers])

    ref_centroid_static = ref_markers_static.mean(axis=0)
    marker_offset = static_markers["RMidElb"].mean(axis=0) - ref_centroid_static
    upper_arm_segment = dynamic_pos_data_lib["RUPA"]["RMidElb"]

    est_marker_position = []
    for frame in range(dynamic_marker_data.shape[0]):  # Iterate over all frames
        # Get known marker positions at this frame
        ref_positions = []
        for z in range(len(ref_markers_dyanamic)):
            ref_positions.append(ref_markers_dyanamic[z][frame])

        ref_positions = np.array(ref_positions)
        # Calculate centroid of the known markers in this frame
        ref_centroid_dynamic = ref_positions.mean(axis=0)

        # Solve for rotation that maps static ref markers to current ref positions
        # Kabsch algorithm
        H = (ref_markers_static - ref_centroid_static).T @ (ref_positions - ref_centroid_dynamic)
        U, _, Vt = np.linalg.svd(H)
        R = Vt.T @ U.T

        # Handle reflection (ensure a proper rotation)
        if np.linalg.det(R) < 0:
            Vt[-1, :] *= -1
            R = Vt.T @ U.T

        # Reconstruct missing marker
        est_marker_position1 = R @ marker_offset + ref_centroid_dynamic
        upper_arm_segment[frame] = est_marker_position1
        
"""