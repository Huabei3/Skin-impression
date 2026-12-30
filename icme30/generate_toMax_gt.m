%% GENERATE_TOMAX_GT
% 独立生成 10 个 toMax_gt_{attribute_serial}.xlsx
% 基于已有的 rendered_face 文件 + 源数据中的 labNscore / ellipPara
%
% 每个 xlsx 对应 model_group 下的一个一级子文件夹 (attribute_serial):
%   01Preference, 02Attractiveness, 03Feminine, 04Cooperative,
%   05Youth, 06Healthy, 07Fidelity, 08Harmony, 09Fair, 10Ruddy
%
% 输出:
%   gt/toMax_gt_{attribute_serial}.xlsx  -> 每个 scenePerson 一个 sheet
%     sheet 列: original_name | preference_score | L* | a* | b*
%
% 依赖:
%   - 需要 rendered_face/{scenePerson}/ 下已有 _face.jpg 文件
%   - 需要 toMax_MSCAN 下的 labNscore 和 ellipPara 数据

%% ====================== 用户可配置区域 ======================
TEST_FIRST = false;   % <-- 首次测试设为 true
ONLY_FIDELITY = true; % <-- true=只更新 07Fidelity 的 xlsx, false=全部10个

new_names = {'f04','f05','f06','m04','m05','m06',...
             'f01','f02','f03','m01','m02','m03',...
             'f07','f08','m07','m08',...
             'f09','f10','m09','m10'};

% 与 new_names 一一对应的后缀 (i / r / 其他)
suffixes = [repmat({'i'}, 1, 20)];
% suffixes = [repmat({'r'}, 1, 20)];

if TEST_FIRST
    scenePersons = {'f01i'};
    fprintf('[TEST MODE] 仅测试: f01i\n');
else
    assert(numel(new_names)==numel(suffixes), ...
        'new_names 与 suffixes 长度必须相同');
    scenePersons = cell(size(new_names));
    for k = 1:numel(new_names)
        scenePersons{k} = [new_names{k}, suffixes{k}];
    end
end

srcRootBase = fullfile("D:\work\VIVOSkinExpe\toMax_MSCAN");

% ---- 10 个 attribute_serial (model_group 下的一级子文件夹) ----
attributeSerials = {'01Preference', '02Attractiveness', '03Feminine', ...
                    '04Cooperative', '05Youth', '06Healthy', '07Fidelity', ...
                    '08Harmony', '09Fair', '10Ruddy'};

if TEST_FIRST
    dstRoot = fullfile(pwd, "TEST_FIRST");
else
    dstRoot = fullfile(pwd);
end

%% ====================== 创建输出目录 ======================
outGt = fullfile(dstRoot, 'gt');
if ~exist(outGt, 'dir'), mkdir(outGt); end

%% ====================== 逐 attribute_serial 生成 xlsx ======================
if ONLY_FIDELITY
    attrLoop = 7;  % 07Fidelity
    fprintf('[ONLY_FIDELITY MODE] 仅更新 07Fidelity\n');
else
    attrLoop = 1:numel(attributeSerials);
end

for attrIdx = attrLoop
    attrSerial = attributeSerials{attrIdx};
    xlsxPath = fullfile(outGt, sprintf('toMax_gt_%s.xlsx', attrSerial));

    fprintf('\n%s\n', repmat('#',1,70));
    fprintf('### 开始处理 attribute_serial: %s  [%d/%d]\n', ...
        attrSerial, attrIdx, numel(attributeSerials));
    fprintf('%s\n', repmat('#',1,70));

    hasAnySheet = false;  % 标记是否至少写入了 1 个 sheet

    %% ---------- 循环处理每个 scenePerson ----------
    for spIdx = 1:numel(scenePersons)
        scenePerson = scenePersons{spIdx};
        fprintf('\n%s\n', repmat('=',1,60));
        fprintf('[%s][GT %d/%d] %s\n', attrSerial, spIdx, numel(scenePersons), scenePerson);
        fprintf('%s\n', repmat('=',1,60));

        srcRoot = fullfile(srcRootBase, scenePerson);
        if ~exist(srcRoot, 'dir')
            warning('目录不存在，跳过: %s', srcRoot);
            continue;
        end

        % ---- 使用当前 attribute_serial 替换原来的 '01Preference' ----
        % attrIdx==7 -> 07Fidelity 数据在 model_group 下（非 non_model）
        if attrIdx == 7
            dataParent = 'model_group';
        else
            dataParent = 'non_model';
        end
        matDir   = fullfile(srcRoot, dataParent, attrSerial, 'labNscore');
        ellipDir = fullfile(srcRoot, dataParent, attrSerial, 'ellipPara');

        % 输出目录中查找已处理的 face 文件
        outFace = fullfile(dstRoot, 'rendered_face', scenePerson);
        if ~exist(outFace, 'dir')
            warning('rendered_face 目录不存在: %s，跳过', outFace);
            continue;
        end

        %% ---------- 检查 labNscore 和 ellipPara 目录是否存在 ----------
        matDirExists   = exist(matDir, 'dir');
        ellipDirExists = exist(ellipDir, 'dir');

        %% ---------- 扫描 face 文件并分组 ----------
        faceFiles = dir(fullfile(outFace, strcat(scenePerson, '*_face.jpg')));
        groupMap = containers.Map('KeyType', 'char', 'ValueType', 'any');

        for k = 1:length(faceFiles)
            name = faceFiles(k).name;
            % 例: f01ih3k_01_face.jpg  -> group=h3k, idx=01
            pat = ['^' scenePerson '([a-zA-Z0-9]+)_(\d{2})_face\.jpg$'];
            tokens = regexp(name, pat, 'tokens');
            if isempty(tokens), continue; end
            grp = lower(tokens{1}{1});
            idx = str2double(tokens{1}{2});
            if ~isKey(groupMap, grp)
                groupMap(grp) = {};
            end
            lst = groupMap(grp);
            lst{end+1} = struct('name', name, 'idx', idx);
            groupMap(grp) = lst;
        end

        groupNames = sort(keys(groupMap));
        fprintf('[INFO] 发现 %d 个 face group: %s\n', length(groupNames), strjoin(groupNames, ', '));

        if isempty(groupNames)
            warning('场景 %s 没有找到 face 文件，跳过', scenePerson);
            continue;
        end

        %% ---------- 尝试加载 ellipPara ----------
        ellipDataLoaded = false;
        if ellipDirExists
            ellipPath = fullfile(ellipDir, 'fitRes.mat');
            if exist(ellipPath, 'file')
                ellipData = load(ellipPath);
                par_all = ellipData.par_all;
                fprintf('[INFO] fitRes.mat loaded, par_all size = %s\n', mat2str(size(par_all)));
                ellipDataLoaded = true;
            else
                warning('fitRes.mat 不存在: %s', ellipPath);
            end
        else
            warning('ellipPara 目录不存在: %s', ellipDir);
        end

        %% ---------- 逐 group 生成 GT 记录 ----------
        allRecords = cell(0, 5);  % {original_name, score, L, a, b}

        for g = 1:length(groupNames)
            grp = groupNames{g};
            lst = groupMap(grp);
            idxs = cellfun(@(x) x.idx, lst);
            [~, ord] = sort(idxs);
            lst = lst(ord);

            nImg = numel(lst);

            % ---- 加载 labNscore ----
            p_group = NaN(nImg, 1);
            average_bf = [];

            if matDirExists
                matName = sprintf('labNscore_group%s%s.mat', scenePerson, grp);
                matPath = fullfile(matDir, matName);
                if exist(matPath, 'file')
                    m = load(matPath);
                    p_group_raw = m.p_group(:);
                    nMat = numel(p_group_raw);
                    nUse = min(nMat, nImg);
                    if nMat ~= nImg
                        warning('group %s: mat样本数(%d) ~= face数(%d)，使用前%d个', grp, nMat, nImg, nUse);
                    end
                    p_group(1:nUse) = p_group_raw(1:nUse);
                    if isfield(m, 'average_bf') && ~isempty(m.average_bf)
                        average_bf = m.average_bf;
                    end
                else
                    warning('跳过 group %s: 找不到 %s', grp, matPath);
                end
            else
                warning('labNscore 目录不存在: %s', matDir);
            end

            % ---- center L,a,b ----
            if ~isempty(average_bf)
                centerL = double(average_bf(1));
            else
                centerL = NaN;
            end

            if ellipDataLoaded
                names = string(vertcat(ellipData.picname_check{:}));
                n = size(par_all,1);
                assert(numel(names)>=n && all(startsWith(names(1:n),scenePerson)) && ~any(startsWith(names(n+1:end),scenePerson)), 'Ambiguous name history');
                parRow = find(names(1:n)==string([scenePerson grp]));
                if isempty(parRow) && all(isnan(p_group))
                    centerA=NaN; centerB=NaN;
                else
                    assert(isscalar(parRow), 'Missing or duplicate fit for %s%s',scenePerson,grp);
                    centerA = double(par_all(parRow, 4));
                    centerB = double(par_all(parRow, 5));
                end
            else
                centerA = NaN;
                centerB = NaN;
            end
            center_pre = [centerL, centerA, centerB];

            fprintf('  [group] %s: %d 条记录 | center L=%.3f a=%.3f b=%.3f\n', ...
                grp, nImg, centerL, centerA, centerB);

            % ---- 生成 GT 记录 (缺失数据填 NaN) ----
            for i = 1:nImg
                originalName = lst{i}.name(1:end-9);  % 去掉 _face.jpg
                allRecords(end+1, :) = {originalName, ...
                    double(p_group(lst{i}.idx)), ...
                    double(center_pre(1)), ...
                    double(center_pre(2)), ...
                    double(center_pre(3))};
            end
        end

        %% ---------- 写入 Excel (每个 scenePerson 一个 sheet) ----------
        if ~isempty(allRecords)
            T = cell2table(allRecords, 'VariableNames', ...
                {'original_name', 'preference_score', 'L*', 'a*', 'b*'});

            try
                writetable(T, xlsxPath, 'Sheet', scenePerson);
                fprintf('\n[INFO] Excel GT 已写入: %s (sheet: %s), 共 %d 条\n', ...
                    xlsxPath, scenePerson, height(T));
                hasAnySheet = true;
            catch ME
                warning('无法写入Excel文件 (可能被占用): %s', ME.message);
                csvPath = fullfile(outGt, sprintf('toMax_gt_%s_%s.csv', attrSerial, scenePerson));
                writetable(T, csvPath);
                fprintf('\n[INFO] 已保存为CSV备份: %s, 共 %d 条\n', csvPath, height(T));
                hasAnySheet = true;
            end
        else
            warning('场景 %s 没有生成任何 GT 记录', scenePerson);
        end
    end  % scenePerson loop

    %% ---------- 如果没有任何 sheet，创建一个占位 sheet ----------
    if ~hasAnySheet
        warning('[%s] 没有任何 scenePerson 生成了有效记录，创建占位 sheet', attrSerial);
        placeholder = cell2table(cell(0,5), 'VariableNames', ...
            {'original_name', 'preference_score', 'L*', 'a*', 'b*'});
        try
            writetable(placeholder, xlsxPath, 'Sheet', 'placeholder');
        catch
            warning('无法创建占位 xlsx: %s', xlsxPath);
        end
    end
end  % attribute_serial loop

%% ====================== 打印摘要 ======================
fprintf('\n%s\n', repmat('=',1,70));
fprintf('全部 GT Excel 生成完成!\n');
fprintf('共生成 %d 个 xlsx 文件，%d 个场景\n', numel(attributeSerials), numel(scenePersons));
fprintf('输出目录: %s\n', outGt);
fprintf('文件列表:\n');
for attrIdx = 1:numel(attributeSerials)
    xlsxPath = fullfile(outGt, sprintf('toMax_gt_%s.xlsx', attributeSerials{attrIdx}));
    if exist(xlsxPath, 'file')
        fprintf('  [OK] %s\n', xlsxPath);
    else
        fprintf('  [MISS] %s\n', xlsxPath);
    end
end
fprintf('%s\n', repmat('=',1,70));
