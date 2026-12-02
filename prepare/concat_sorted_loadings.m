%% concat_sorted_loadings.m
% 将4个人种的 Sorted_by_AbsLoading 前4列垂直拼接为汇总表
%
% 输出:
%   sorted_loadings_4races_full.xlsx  → 附录用 (所有行)
%   sorted_loadings_4races_top3.xlsx  → 正文用 (每PC仅Top3)
%
% 开关: text_language = 'eng' | 'ch'
%
% Kenzie, 2026-06-17

clear; clc;

%% ======================== 配置 ========================
base_dir = 'D:\work\VIVOSkinExpe\deepskin\prepare\attr_analysis\sepaiOr_0';

% ===== ★ 语言开关 =====
text_language = 'ch';   % 'eng' | 'ch'

% 人种定义
nations = {'01_AS', '02_CA', '03_SA', '04_AF'};

if strcmp(text_language, 'ch')
    nation_names = {'亚洲人', '高加索人', '南亚人', '非洲人'};
    attr_map = containers.Map(...
        {'Preference','Attractiveness','Feminine','Cooperative','Youth','Healthy','Fidelity','Harmony','Fair','Ruddy'}, ...
        {'喜好的','有吸引力的','女性化的','友善的','年轻的','健康的','真实还原的','与环境适配的','白皙的','红润的'});
else
    nation_names = {'Asian', 'Caucasian', 'South Asian', 'African'};
    attr_map = containers.Map();  % 英文不翻译
end

% 最多取前 N 个 PC
n_pc_max = 4;

%% ======================== 读取 + 拼接 ========================
fprintf('=== 拼接4人种 Sorted_by_AbsLoading ===\n');

all_cells = {};  % 最终输出的 cell 数组

for n = 1:length(nations)
    nation_dir = nations{n};
    nation_label = nation_names{n};
    
    fpath = fullfile(base_dir, nation_dir, 'pca_loadings.xlsx');
    if ~exist(fpath, 'file')
        warning('文件不存在: %s', fpath);
        continue;
    end
    
    fprintf('[%d/%d] %s (%s)\n', n, length(nations), nation_dir, nation_label);
    
    % 读取 Sorted_by_AbsLoading sheet
    T = readtable(fpath, 'Sheet', 'Sorted_by_AbsLoading');
    
    % 取前 n_pc_max 列
    n_pc = min(n_pc_max, width(T));
    pc_cols = T.Properties.VariableNames(1:n_pc);
    
    % ---- 第一张子表: 写表头行 ----
    if n == 1
        header_row = cell(1, n_pc);
        for pc = 1:n_pc
            col_name = pc_cols{pc};
            idx = regexp(col_name, 'PC\d+', 'once');
            if ~isempty(idx)
                header_row{pc} = col_name(idx:idx+2);
            else
                header_row{pc} = col_name;
            end
        end
        all_cells(end+1, :) = header_row;
    end
    
    % ---- 人种标签行 ----
    nation_row = cell(1, n_pc);
    nation_row{1} = nation_label;
    for pc = 2:n_pc
        nation_row{pc} = '';
    end
    all_cells(end+1, :) = nation_row;
    
    % ---- 数据行 ----
    n_rows = height(T);
    for r = 1:n_rows
        data_row = cell(1, n_pc);
        for pc = 1:n_pc
            raw_val = T{r, pc_cols{pc}};
            if iscell(raw_val)
                cell_str = char(raw_val{1});
            elseif ischar(raw_val) || isstring(raw_val)
                cell_str = char(raw_val);
            elseif isnumeric(raw_val)
                cell_str = num2str(raw_val);
            else
                cell_str = '';
            end
            % 翻译属性名 (中文模式)
            if strcmp(text_language, 'ch') && ~isempty(cell_str)
                paren_idx = strfind(cell_str, ' (');
                if ~isempty(paren_idx)
                    attr_en = cell_str(1:paren_idx(1)-1);
                    suffix = cell_str(paren_idx(1):end);
                    if isKey(attr_map, attr_en)
                        cell_str = [attr_map(attr_en), suffix];
                    end
                end
            end
            data_row{pc} = cell_str;
        end
        all_cells(end+1, :) = data_row;
    end
    
    % 空行分隔
    all_cells(end+1, :) = cell(1, n_pc);
end

%% ======================== 写入 xlsx (两个版本) ========================

% 辅助函数: 写 table 到 xlsx
write_table = @(cells, fname) writetable(...
    cell2table(cells(2:end, :), 'VariableNames', matlab.lang.makeValidName(cells(1, :))), fname);

% --- 版本1: 完整版 (附录) ---
out_full = fullfile(base_dir, 'sorted_loadings_4races_full.xlsx');
write_table(all_cells, out_full);
fprintf('\n[附录] 完整版: %s  (%d 行)\n', out_full, size(all_cells, 1));

% --- 版本2: Top 3 版 (正文) ---
% 每个 nation 只保留前3行 + 人种标签 + 表头
top3_cells = {};
rows_kept = 0;
for c = 1:size(all_cells, 1)
    row = all_cells(c, :);
    % 判断当前行类型
    first_cell = row{1};
    
    if c == 1
        % 表头行: 保留
        top3_cells(end+1, :) = row;
    elseif ~isempty(first_cell) && any(strcmp(first_cell, nation_names))
        % 人种标签行: 保留
        top3_cells(end+1, :) = row;
        rows_kept = 0;  % 重置计数
    elseif isempty(first_cell) || all(cellfun(@isempty, row))
        % 空行 (分隔或nation末尾): 当前nation结束后保留一个空行
        top3_cells(end+1, :) = row;
    elseif rows_kept < 3
        % 前3行数据: 保留
        top3_cells(end+1, :) = row;
        rows_kept = rows_kept + 1;
    end
    % else: 第4行及以后 → 跳过
end

out_top3 = fullfile(base_dir, 'sorted_loadings_4races_top3.xlsx');
write_table(top3_cells, out_top3);
fprintf('[正文] Top 3 版: %s  (%d 行)\n', out_top3, size(top3_cells, 1));
