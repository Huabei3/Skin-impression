mat_path = 'D:\work\VIVOSkinExpe\PeggySkinBackup\B_dataset\D_ZJU_entire_skin\ZJU_skin_database\B_Tables\Peggy_VIVO_table.mat';
out_csv  = 'D:\work\VIVOSkinExpe\deepskin\peggy_fit_lab_long.csv';

S = load(mat_path);
T = S.fit_table;
n = height(T);
fprintf('fit_table rows = %d\n', n);

attr  = string(T.attribute);
model = string(T.model_id);
ot    = string(T.observer_type);
scene = string(T.scene);
light = string(T.lighting);

fid = fopen(out_csv, 'w');
fprintf(fid, 'attribute,model_id,observer_type,scene,scene_ior,scene_code,lighting,i_point,L,a,b\n');

sizes = zeros(n, 1);
for i = 1:n
    L = T.lab_values{i};
    sizes(i) = size(L, 1);
    if isempty(L)
        continue;
    end
    sc = scene(i);
    if startsWith(sc, "inLab ")
        ior = "i"; code = extractAfter(sc, "inLab ");
    elseif startsWith(sc, "night ")
        ior = "r"; code = extractAfter(sc, "night ");
    else
        ior = "?"; code = sc;
    end
    for p = 1:size(L, 1)
        fprintf(fid, '%s,%s,%s,%s,%s,%s,%s,%d,%.6f,%.6f,%.6f\n', ...
            attr(i), model(i), ot(i), sc, ior, code, light(i), p, L(p, 1), L(p, 2), L(p, 3));
    end
end
fclose(fid);

fprintf('lab_values row-count: min=%d max=%d  (unique=%s)\n', ...
    min(sizes), max(sizes), mat2str(unique(sizes)'));
fprintf('wrote %s\n', out_csv);
