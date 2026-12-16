function reference_b1(analysis_dir, render_dir, archive, destination)
% Run only in a fresh MATLAB batch process. The original noUni starts a pool.
origin = pwd;
cleanup = onCleanup(@()cd(origin));
cd(analysis_dir);
addpath(fullfile(analysis_dir,'utils'));
addpath(fullfile(render_dir,'utils'));
addpath(fullfile(analysis_dir,'utils'),'-begin');
assert(strcmpi(which('CAT16_D'),fullfile(analysis_dir,'utils','CAT16_D.m')));
cal = fullfile(render_dir,'A_characterization','display_model');
fwd = fullfile(cal,'datai_ipv18_3.mat');
rev = fullfile(cal,'data_ipv18_3.mat');
refs = dir(fullfile(archive,'*','non_model','01Preference','labNscore','*picname_check.mat'));
assert(length(refs)==40);
scene = strings(700,1);
w = zeros(700,3); degree=zeros(700,1);
seen=0;
for k=1:numel(refs)
    b=load(fullfile(refs(k).folder,refs(k).name));
    gr=load(fullfile('optimizedD','backGroundGray',refs(k).name(1:4)+".mat"));
    for j=1:numel(b.picname_check)
        seen=seen+1;
        scene(seen)=string(b.picname_check{j});
        [c,w(seen,:)]=find_CCT_combi(scene(seen));
        degree(seen)=calculateD(c,0,'efit_p',gr.xyz_gray(j,2));
        assert(max(abs(w(seen,:)-b.XYZw_pre(j,:)))<1e-10 && abs(degree(seen)-b.D(j))<1e-12);
    end
end
assert(seen==700); disp('700 scenes OK');
rng(42);
rgb=[0 0 0;255 255 255;255 0 0;0 255 0;0 0 255;1 2 3; 127.5 31.875 63.75;255*rand(121,3)];
xyz=lut3d_rgb2xyz1(rgb,fwd);
adapted=zeros(seen*size(rgb,1),3);
for j=1:seen
    rows=(j-1)*size(rgb,1)+(1:size(rgb,1));
    adapted(rows,:)=CAT16_D(xyz,w(j,:),[94.811 100 107.304],degree(j));
end
disp(which('lut3d_xyz2rgbKDitp1_noUni'));
out=lut3d_xyz2rgbKDitp1_noUni(adapted,rev);
names=cellstr(scene);
save(destination,'names','w','degree','rgb','xyz','adapted','out','-v7');
disp('B1 REFERENCE SAVED');
