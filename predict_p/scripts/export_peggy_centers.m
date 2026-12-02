mat_path = 'D:\work\VIVOSkinExpe\PeggySkinBackup\B_dataset\D_ZJU_entire_skin\ZJU_skin_database\B_Tables\Peggy_VIVO_table.mat';
out_csv  = 'D:\work\VIVOSkinExpe\deepskin\peggy_fit_centers.csv';

S = load(mat_path);
T = S.fit_table;
n = height(T);

attr  = string(T.attribute);
model = string(T.model_id);
ot    = string(T.observer_type);
scene = string(T.scene);
light = string(T.lighting);

fid = fopen(out_csv, 'w');
fprintf(fid, 'attribute,model_id,observer_type,scene,scene_ior,scene_code,lighting,CCT,illuminance,n_points,center_L,center_a,center_b,avg_L,avg_a,avg_b\n');

for i = 1:n
    sc = scene(i);
    if startsWith(sc, "inLab ")
        ior = "i"; code = extractAfter(sc, "inLab ");
    elseif startsWith(sc, "night ")
        ior = "r"; code = extractAfter(sc, "night ");
    else
        ior = "?"; code = sc;
    end
    lv = T.lab_values{i};
    c  = T.lab_center{i};
    av = T.average_lab{i};
    if isempty(c), c = [NaN NaN NaN]; end
    if isempty(av), av = [NaN NaN NaN]; end
    cct = T.CCT(i);   if iscell(cct),   cct = cct{1};   end
    lux = T.illuminance(i); if iscell(lux), lux = lux{1}; end
    fprintf(fid, '%s,%s,%s,%s,%s,%s,%s,%s,%s,%d,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f\n', ...
        attr(i), model(i), ot(i), sc, ior, code, light(i), ...
        string(cct), string(lux), size(lv, 1), ...
        double(c(1)), double(c(2)), double(c(3)), double(av(1)), double(av(2)), double(av(3)));
end
fclose(fid);
fprintf('wrote %s (%d rows)\n', out_csv, n);
