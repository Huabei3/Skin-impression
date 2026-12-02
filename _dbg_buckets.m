% 临时调试: 按组统计每个 csv 落在哪个分类桶
EXP_DIR = 'D:\work\VIVOSkin_phase2\ExpRes';
MIN_BYTES = 8*1024;
OBS_SETS = { ...
    {'Malvin','Jerome','moussa','viva','philippe'}, ...
    {'NIWE','LUKE MARRION MARUFU','Balima Miguel','TANATSWA MUKOKANDUKU','TANATSWA GWABADA'} };
ATTRS = {'Preference','Attractiveness','Feminine','Cooperative','Youth','Healthy','Fidelity','Harmony','Fair','Ruddy'};

OBS_INDEX = containers.Map('KeyType','char','ValueType','double');
for si = 1:numel(OBS_SETS)
    for ii = 1:numel(OBS_SETS{si})
        OBS_INDEX(norm_name(OBS_SETS{si}{ii})) = ii;
    end
end
ATTR_INDEX = containers.Map('KeyType','char','ValueType','double');
for a = 1:numel(ATTRS), ATTR_INDEX(lower(ATTRS{a})) = a; end

FOLDER_PAT = '^com\.example\.(?<m>[a-zA-Z0-9]+)(?<ir>[ir])p2$';
FILE_PAT   = '^(?<obs>.+?)_(?<attr>[^_]+)_(?<ts>\d{8}_\d{6})_result_(?<fld>.+)\.csv$';

folders = dir(EXP_DIR);
folders = folders([folders.isdir] & ~ismember({folders.name}, {'.','..'}));
fprintf('%-10s %6s %6s %6s %6s %6s %6s\n','group','all','cand','obsX','atrX','fldX','small');
for fi = 1:numel(folders)
    fname = folders(fi).name;
    tm = regexp(fname, FOLDER_PAT, 'names', 'once');
    if isempty(tm), continue; end
    group = [tm.m, tm.ir];
    fl = dir(fullfile(EXP_DIR, fname, '**', '*.csv'));
    c = [0 0 0 0 0 0];
    for k = 1:numel(fl)
        c(1) = c(1)+1;
        tk = regexp(fl(k).name, FILE_PAT, 'names', 'once');
        if isempty(tk), continue; end
        if ~strcmpi(tk.fld, fname), c(6) = c(6)+1; continue; end
        if ~isKey(OBS_INDEX, norm_name(tk.obs)), c(3) = c(3)+1; continue; end
        if ~isKey(ATTR_INDEX, lower(tk.attr)), c(4) = c(4)+1; continue; end
        if fl(k).bytes < MIN_BYTES, c(5) = c(5)+1; continue; end
        c(2) = c(2)+1;
    end
    fprintf('%-10s %6d %6d %6d %6d %6d %6d\n', group, c);
end

function s = norm_name(s)
s = strtrim(s);
s = regexprep(s, '\s+', ' ');
s = upper(s);
end
