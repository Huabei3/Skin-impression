% ============================================================
% generate_summary_pearson.m
% 从 test_results_{exp}_{race}.xlsx 提取 pearson_r 生成汇总 CSV
% 用法: 在 test_results 目录下运行 generate_summary_pearson
% ============================================================

clear; clc;

folder = fileparts(mfilename('fullpath'));
cd(folder);

exps = {'full_v3_loss_mask', 'full_v1_loss_mask', ...
        'ablation_face_only_loss_mask_v3', ...
        'ablation_concat_loss_mask_v3', ...
        'ablation_resnet50_loss_mask_v3'};
races = {'SA','CA','AS','AF'};
attrs = {'01Preference','02Attractiveness','03Feminine','04Cooperative', ...
         '05Youth','06Healthy','07Fidelity','08Harmony','09Fair','10Ruddy'};

% 结果表头
result = cell(length(exps)*length(races)+1, 2+length(attrs));
result(1,:) = [{'model_variation','RACE'}, attrs];

row = 1;
for i = 1:length(exps)
    for j = 1:length(races)
        fname = sprintf('test_results_%s_%s.xlsx', exps{i}, races{j});
        if ~exist(fname, 'file')
            fprintf('MISSING: %s\n', fname);
            continue;
        end
        row = row + 1;
        result{row, 1} = exps{i};
        result{row, 2} = races{j};

        for k = 1:length(attrs)
            sheet_name = sprintf('Overall_%s', attrs{k});
            try
                % 尝试读取 sheet
                [~, ~, raw] = xlsread(fname, sheet_name);
            catch
                result{row, 2+k} = 'N/A';
                continue;
            end

            % 在 A 列找 "pearson" 或 "pearson_r"
            val = 'N/A';
            for r = 2:min(size(raw,1), 30)
                metric = raw{r, 1};
                if ischar(metric) && (strcmp(metric, 'pearson') || strcmp(metric, 'pearson_r'))
                    v = raw{r, 2};
                    if isnumeric(v)
                        val = v;
                    elseif ischar(v)
                        val = str2double(v);
                    end
                    if ~isnan(val)
                        result{row, 2+k} = val;
                    end
                    break;
                end
            end
        end
        fprintf('OK %s %s\n', exps{i}, races{j});
    end
end

% 写入 CSV
out_csv = fullfile(folder, 'summary_pearson.csv');
fid = fopen(out_csv, 'w');
for i = 1:size(result, 1)
    for j = 1:size(result, 2)
        v = result{i, j};
        if isnumeric(v)
            fprintf(fid, '%.6f', v);
        elseif ischar(v)
            fprintf(fid, '%s', v);
        end
        if j < size(result, 2)
            fprintf(fid, ',');
        end
    end
    fprintf(fid, '\n');
end
fclose(fid);
fprintf('\nSaved: %s (%d rows)\n', out_csv, size(result,1)-1);
