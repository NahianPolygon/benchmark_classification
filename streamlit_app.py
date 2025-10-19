import streamlit as st
st.set_page_config(layout="wide")
import os
from PIL import Image
import csv

# Define paths
ROOT_DIR = '.'
FRONT_DIR = os.path.join(ROOT_DIR, 'front')
BACK_DIR = os.path.join(ROOT_DIR, 'back')
LABELS_CSV = os.path.join(ROOT_DIR, 'labels_merged.csv')

CLASS_LABELS = [
    'blurry', 'photocopies', 'hazy', 'dark_low_brightness',
    'over_exposed', 'screen_captured', 'noisy_background', 'warped', 'angled', 'reflection', 'fade_distort', 'shadow', 'not_human_readable'
]


def read_labels(csv_path):
    labels = {}
    if not os.path.exists(csv_path):
        return labels
    with open(csv_path, newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            id_ = row.get('id')
            if not id_:
                continue
            labels[id_] = {}
            for label in CLASS_LABELS:
                val = row.get(label, '')
                labels[id_][label] = str(val).strip().lower() in ('true', '1', 'yes', 'y', 't')
    return labels

def write_labels(csv_path, labels_map):
    # labels_map: {id: {label: bool}}
    rows = []
    for id_ in sorted(labels_map.keys()):
        row = {'id': id_}
        for label in CLASS_LABELS:
            row[label] = 'True' if labels_map[id_].get(label, False) else 'False'
        rows.append(row)
    with open(csv_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=['id'] + CLASS_LABELS)
        writer.writeheader()
        for r in rows:
            writer.writerow(r)

# Get matching basenames from root front/back
def list_basenames(directory):
    if not os.path.isdir(directory):
        return set()
    return set(os.path.splitext(f)[0] for f in os.listdir(directory) if os.path.isfile(os.path.join(directory, f)))

front_files = list_basenames(FRONT_DIR)
back_files = list_basenames(BACK_DIR)
matching_basenames = sorted(list(front_files & back_files))

# Load existing labels
labels_map = read_labels(LABELS_CSV)

# Pre-populate labels_map with all matching basenames (default False) so counts include all images
new_ids_added = False
for basename in matching_basenames:
    if basename not in labels_map:
        labels_map[basename] = {label: False for label in CLASS_LABELS}
        new_ids_added = True

# Ensure existing rows include any newly added label columns (default False)
added_missing_label = False
for id_, row in labels_map.items():
    for label in CLASS_LABELS:
        if label not in row:
            row[label] = False
            added_missing_label = True

# If we added new ids or added missing label columns, write back to CSV
if new_ids_added or added_missing_label:
    try:
        write_labels(LABELS_CSV, labels_map)
    except Exception:
        # silently continue; write error will show when user saves from UI
        pass

# Sidebar: class image counts from CSV
st.sidebar.header('Class Image Counts')
# Toggle to ignore entries marked as not_human_readable when computing counts
ignore_nhr = st.sidebar.checkbox('Ignore `not_human_readable` in counts', value=False)
for label in CLASS_LABELS:
    if ignore_nhr:
        count = sum(1 for v in labels_map.values() if v.get(label) and not v.get('not_human_readable', False))
    else:
        count = sum(1 for v in labels_map.values() if v.get(label))
    st.sidebar.write(f"{label}: {count}")

# Progress: labeled pairs vs total matching pairs
# Consider only ids that have front+back (matching_basenames) and optionally ignore not_human_readable
def _is_labeled(entry):
    # consider an id labeled if any class (other than none) is True
    return any(bool(entry.get(lb, False)) for lb in CLASS_LABELS)

# Compute total and labeled counts restricted to matching basenames
if matching_basenames:
    if ignore_nhr:
        valid_ids = [id_ for id_ in matching_basenames if not labels_map.get(id_, {}).get('not_human_readable', False)]
    else:
        valid_ids = list(matching_basenames)
    total_pairs = len(valid_ids)
    labeled_pairs = sum(1 for id_ in valid_ids if _is_labeled(labels_map.get(id_, {})))
else:
    total_pairs = 0
    labeled_pairs = 0

# Avoid division by zero
progress_fraction = (labeled_pairs / total_pairs) if total_pairs > 0 else 0.0
st.sidebar.markdown('---')
st.sidebar.write(f"Labeled pairs: {labeled_pairs} / {total_pairs}")
st.sidebar.progress(progress_fraction)

# Filter select (default None). When a filter is active, show a paginated thumbnail gallery of matching pairs.
filter_options = ['None'] + CLASS_LABELS
filter_by = st.sidebar.selectbox('Filter by class', filter_options, index=0, key='filter_by')

# Automatically enable preview grid when the user filters by 'angled'
if filter_by == 'angled':
    st.session_state['preview_grid'] = True

# Sidebar control: pairs per row
pairs_per_row = st.sidebar.slider('Pairs per row', min_value=1, max_value=3, value=2)

def _get_filtered_ids(label_name):
    if label_name == 'None':
        return []
    ids = [id_ for id_, row in labels_map.items() if row.get(label_name)]
    if ignore_nhr:
        ids = [id_ for id_ in ids if not labels_map.get(id_, {}).get('not_human_readable', False)]
    return sorted(ids)

# If a filter is selected, show gallery and stop further page rendering (user can Open to jump to single view)
if filter_by != 'None':
    filtered_ids = _get_filtered_ids(filter_by)
    total = len(filtered_ids)
    st.header(f"Gallery: {filter_by} ({total})")
    # pagination state
    page_size = 24
    total_pages = max(1, (total + page_size - 1) // page_size)
    if 'gallery_page' not in st.session_state:
        st.session_state.gallery_page = 1

    cols_page = st.columns([1, 1, 3, 1, 1])
    with cols_page[0]:
        if st.button('Prev') and st.session_state.gallery_page > 1:
            st.session_state.gallery_page -= 1
    with cols_page[4]:
        if st.button('Next') and st.session_state.gallery_page < total_pages:
            st.session_state.gallery_page += 1
    cols_page[2].write(f"Page {st.session_state.gallery_page} / {total_pages}")

    start = (st.session_state.gallery_page - 1) * page_size
    end = min(total, start + page_size)
    page_items = filtered_ids[start:end]

    # show thumbnails in a grid controlled by sidebar `pairs_per_row`
    thumbs_per_row = pairs_per_row
    for row_start in range(0, len(page_items), thumbs_per_row):
        row_items = page_items[row_start:row_start + thumbs_per_row]
        cols_row = st.columns(len(row_items))
        for c, id_ in zip(cols_row, row_items):
            front_thumb_path = os.path.join(FRONT_DIR, id_ + os.path.splitext(next((f for f in os.listdir(FRONT_DIR) if os.path.splitext(f)[0]==id_), id_ + '.png'))[1])
            back_thumb_path = os.path.join(BACK_DIR, id_ + os.path.splitext(next((f for f in os.listdir(BACK_DIR) if os.path.splitext(f)[0]==id_), id_ + '.png'))[1])
            try:
                fimg = Image.open(front_thumb_path)
                bimg = Image.open(back_thumb_path)
                with c:
                    inner_cols = st.columns(2)
                    with inner_cols[0]:
                        st.image(fimg, caption=f'Front: {id_}', use_container_width=True)
                    with inner_cols[1]:
                        st.image(bimg, caption=f'Back: {id_}', use_container_width=True)
                    # Replace Open button with Remove from class button placed below both images
                    btn_key = f'remove_{filter_by}_{id_}'
                    if st.button('Remove from class', key=btn_key):
                        # set this class value to False for this id and persist
                        try:
                            labels_map.setdefault(id_, {})
                            labels_map[id_][filter_by] = False
                            write_labels(LABELS_CSV, labels_map)
                            st.success(f"Removed {id_} from class {filter_by}")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Failed to update labels_merged.csv: {e}")
            except Exception:
                with c:
                    st.write('Missing')

    st.stop()

if not matching_basenames:
    st.warning('No matching front/back images found in `front/` and `back/` folders.')
    st.stop()

# Display previews first, then allow the user to choose the image index below the previews.
# Default the session_state `image_index` if missing so widget keeps state across reruns.
# Use setdefault to avoid setting a widget value and session state value separately
st.session_state.setdefault('image_index', 0)

selected_idx = st.session_state.image_index
selected_basename = matching_basenames[selected_idx]
front_path = os.path.join(FRONT_DIR, selected_basename + os.path.splitext(next((f for f in os.listdir(FRONT_DIR) if os.path.splitext(f)[0]==selected_basename), selected_basename+'.png'))[1])
back_path = os.path.join(BACK_DIR, selected_basename + os.path.splitext(next((f for f in os.listdir(BACK_DIR) if os.path.splitext(f)[0]==selected_basename), selected_basename+'.png'))[1])

# Reset checkboxes when image changes
if 'last_idx' not in st.session_state:
    st.session_state.last_idx = selected_idx
    # initialize session keys for labels using any existing labels for this image
    current_labels = labels_map.get(selected_basename, {})
    for label in CLASS_LABELS:
        st.session_state.setdefault(label, bool(current_labels.get(label, False)))

if selected_idx != st.session_state.last_idx:
    # Save labels for the image we are leaving (so +/- buttons also persist changes)
    try:
        prev_idx = st.session_state.last_idx
        if 0 <= prev_idx < len(matching_basenames):
            prev_basename = matching_basenames[prev_idx]
            entry = {label: bool(st.session_state.get(label, False)) for label in CLASS_LABELS}
            labels_map[prev_basename] = entry
            write_labels(LABELS_CSV, labels_map)
    except Exception:
        # non-fatal: continue even if saving fails
        pass

    # Load labels for the newly selected image into session state
    current_labels = labels_map.get(selected_basename, {})
    for label in CLASS_LABELS:
        st.session_state[label] = bool(current_labels.get(label, False))
    st.session_state.last_idx = selected_idx

def overlay_grid(img, spacing=40, line_color=(255, 0, 0, 120)):
    # img: PIL Image
    overlay = Image.new('RGBA', img.size, (0, 0, 0, 0))
    import PIL.ImageDraw as ImageDraw
    d = ImageDraw.Draw(overlay)
    w, h = img.size
    # draw vertical and horizontal grid lines
    for x in range(0, w, spacing):
        d.line([(x, 0), (x, h)], fill=line_color)
    for y in range(0, h, spacing):
        d.line([(0, y), (w, y)], fill=line_color)
    return Image.alpha_composite(img.convert('RGBA'), overlay)

# Prepare images (apply preview grid if enabled in session state)
front_img = Image.open(front_path)
back_img = Image.open(back_path)
if st.session_state.get('preview_grid', False):
    try:
        front_img = overlay_grid(front_img)
        back_img = overlay_grid(back_img)
    except Exception:
        pass

col1, col2 = st.columns(2)
with col1:
    st.image(front_img, caption=f'Front: {selected_basename}', use_container_width=True)
with col2:
    st.image(back_img, caption=f'Back: {selected_basename}', use_container_width=True)


# Allow the user to choose the image index below the previews. Keep previews
# visible while changing the index and persist selection in session state.
# Do NOT pass `value=` when the widget key already exists in session_state
# to avoid Streamlit warnings.
st.number_input('Image index', min_value=0, max_value=len(matching_basenames)-1, key='image_index')
# Read the (possibly updated) index from session state and update paths.
selected_idx = st.session_state.image_index
selected_basename = matching_basenames[selected_idx]
front_path = os.path.join(FRONT_DIR, selected_basename + os.path.splitext(next((f for f in os.listdir(FRONT_DIR) if os.path.splitext(f)[0]==selected_basename), selected_basename+'.png'))[1])
back_path = os.path.join(BACK_DIR, selected_basename + os.path.splitext(next((f for f in os.listdir(BACK_DIR) if os.path.splitext(f)[0]==selected_basename), selected_basename+'.png'))[1])


# Checkboxes for classes in 3 columns, `reflection` in 4th column, Save button in 5th column
selected_classes = []
cols = st.columns(5)

# Pre-tick checkboxes if image has labels in CSV
current_labels = labels_map.get(selected_basename, {})
# Ensure session_state has keys for each label (use current_labels as default for new keys)
for label in CLASS_LABELS:
    if label not in st.session_state:
        st.session_state[label] = bool(current_labels.get(label, False))

for i, label in enumerate(CLASS_LABELS):
    # Place 'reflection', 'fade_distort', and 'shadow' checkboxes in the 4th column (index 3).
    # Render 'not_human_readable' separately in the 5th column above the preview toggle.
    if label in ('reflection', 'fade_distort', 'shadow'):
        with cols[3]:
            checked = st.checkbox(label, key=label)
            if checked:
                selected_classes.append(label)
    elif label == 'not_human_readable':
        # skip here; will render in cols[4] above the preview toggle
        continue
    else:
        with cols[i % 3]:
            # Do not pass `value=` when the key exists in session_state; widget will use session_state value.
            checked = st.checkbox(label, key=label)
            if checked:
                selected_classes.append(label)

# Add preview toggle above Save in the 5th column
# Initialize preview_grid from the current image's labels if present
with cols[4]:
    # Place the 'not_human_readable' checkbox above the preview toggle (so it's easier to toggle before previewing)
    nhr_checked = st.checkbox('not_human_readable', key='not_human_readable')
    if nhr_checked:
        selected_classes.append('not_human_readable')

    # Keep the preview grid enabled for all classes (including 'angled')
    preview_grid = st.checkbox('Preview angled grid', key='preview_grid')
    if st.button('Save'):
        # update labels_map for this id
        entry = {label: bool(st.session_state.get(label, False)) for label in CLASS_LABELS}
        labels_map[selected_basename] = entry
        try:
            write_labels(LABELS_CSV, labels_map)
            st.success(f"Saved labels for id: {selected_basename}")
        except Exception as e:
            st.error(f"Failed to write labels_merged.csv: {e}")

# ... overlay now applied earlier; no duplicate re-display needed
