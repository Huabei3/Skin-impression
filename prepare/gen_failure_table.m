% ============================================================
% gen_failure_table.m
% 从 test_results_full_v3_loss_mask_{nation}.xlsx 中提取失效场景
% Sheet1: 英文原始表
% Sheet2: 中文翻译表（人种/属性/场景中文化）
% ============================================================
clear; clc;

test_dir = 'D:\work\VIVOSkinExpe\deepskin\results\v3new1\test_results';
output_file = fullfile(test_dir, 'failure_cases_full_v3.xlsx');

nations = {'SA','CA','AS','AF'};
attrs = {'01Preference','02Attractiveness','03Feminine','04Cooperative', ...
         '05Youth','06Healthy','07Fidelity','08Harmony','09Fair','10Ruddy'};

% ===== 中文映射表 =====
nat_map = containers.Map({'SA','CA','AS','AF'}, ...
                         {'亚洲人','高加索人','南亚人','非洲人'});

attr_map = containers.Map({'01Preference','02Attractiveness','03Feminine','04Cooperative', ...
                           '05Youth','06Healthy','07Fidelity','08Harmony','09Fair','10Ruddy'}, ...
                          {'喜好的','有吸引力的','女性化的','友善的','年轻的','健康的', ...
                           '真实还原的','与环境适配的','白皙的','红润的'});

% 场景映射: lab studio + real scenes
scene_map = containers.Map();
% lab: l/m/h prefix + CCT suffix
for cct = [3 4 5 6 7 8]
    for lvl = [100 500 1000]
        prefix = '';
        if lvl == 100; prefix = 'l'; elseif lvl == 500; prefix = 'm'; else; prefix = 'h'; end
        if cct == 6 && lvl == 500
            scene_map(sprintf('%s65', prefix)) = sprintf('6500K %dlx', lvl);
        else
            scene_map(sprintf('%sd65', prefix)) = sprintf('6500K %dlx', lvl);
        end
        scene_map(sprintf('%s%dk', prefix, cct)) = sprintf('%d000K %dlx', cct, lvl);
    end
end
% real scenes (rs01-rs14)
rs_names = {'地下商场','地下商铺','下沉广场','学校食堂','学校餐厅', ...
            '学校咖啡厅','草地顺光','草地侧光','草地逆光','阴天场景', ...
            '日落草地逆光','日落草地侧光','夜景','极暗夜景'};
for i = 1:length(rs_names)
    scene_map(sprintf('rs%02d', i)) = rs_names{i};
end

% ===== Sheet1: 英文原文 =====
all_fails = {};  row = 1;
all_fails(row,:) = {'人种','属性','场景','Pearson_r','类型'};

for ni = 1:length(nations)
    nat = nations{ni};
    fname = fullfile(test_dir, sprintf('test_results_full_v3_loss_mask_%s.xlsx', nat));
    if ~exist(fname, 'file'); continue; end
    for ai = 1:length(attrs)
        attr = attrs{ai};
        sheet_name = sprintf('PerGroup_%s', attr);
        try; [~, ~, raw] = xlsread(fname, sheet_name); catch; continue; end
        for r = 3:size(raw, 1)
            scene = raw{r, 3};
            r_val = raw{r, 5};
            if isempty(scene) || isnumeric(scene); continue; end
            scene = strtrim(scene);
            if isempty(scene); continue; end
            if isnumeric(r_val) && ~isnan(r_val)
                rv = r_val;
            elseif ischar(r_val)
                rv = str2double(r_val);
                if isnan(rv); continue; end
            else
                continue;
            end
            if rv < 0.5
                row = row + 1;
                all_fails{row, 1} = nat;
                all_fails{row, 2} = attr;
                all_fails{row, 3} = scene;
                all_fails{row, 4} = round(rv, 4);
                fail_type = '严重失效'; if rv >= 0.3; fail_type = '轻微失效'; end
                all_fails{row, 5} = fail_type;
            end
        end
    end
end

% 按 Pearson_r 升序
if row > 1
    data_rows = all_fails(2:end, :);
    [~, si] = sort(cell2mat(data_rows(:,4)));
    all_fails(2:end, :) = data_rows(si, :);
end

writecell(all_fails, output_file, 'Sheet', 1);

% ===== Sheet2: 中文翻译 =====
cn_fails = all_fails;  % 复制表头
cn_fails{1,1} = '人种'; cn_fails{1,2} = '属性'; cn_fails{1,3} = '场景'; cn_fails{1,4} = 'Pearson_r'; cn_fails{1,5} = '类型';

for r = 2:size(cn_fails, 1)
    % 翻译人种
    if nat_map.isKey(cn_fails{r,1})
        cn_fails{r,1} = nat_map(cn_fails{r,1});
    end
    % 翻译属性
    if attr_map.isKey(cn_fails{r,2})
        cn_fails{r,2} = attr_map(cn_fails{r,2});
    end
    % 翻译场景
    if scene_map.isKey(cn_fails{r,3})
        cn_fails{r,3} = scene_map(cn_fails{r,3});
    end
    % 翻译类型
    if strcmp(cn_fails{r,5}, '严重失效')
        cn_fails{r,5} = '严重失效';
    else
        cn_fails{r,5} = '轻微失效';
    end
end

writecell(cn_fails, output_file, 'Sheet', 2);

fprintf('Saved: %s\n  Sheet1: English,  Sheet2: Chinese\n  %d failure cases\n', output_file, row-1);
