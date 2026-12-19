% Pre-lab 05, Group 6. Calculations and the two requested figures.
% First run run_constellations.py with radioconda, then run this file in MATLAB.
clear; clc;
set(groot,'DefaultFigureVisible','off');
baseDir=fileparts(fileparts(mfilename('fullpath')));
dataDir=fullfile(baseDir,'data'); figDir=fullfile(baseDir,'figures');
if ~exist(figDir,'dir'), mkdir(figDir); end
Q=@(x)0.5*erfc(x/sqrt(2));
R.symbol_rate_hz=135e3/(1+0.35);
R.bpsk_bit_rate=R.symbol_rate_hz;
R.sample_rate_hz=4*R.symbol_rate_hz;
R.ebn0_db=[4 6 8 10]; gamma=10.^(R.ebn0_db/10);
R.noise_amplitude=sqrt(0.01*4./gamma);
R.bpsk_ber=Q(sqrt(2*gamma));
R.ask_coherent_ber=Q(sqrt(gamma));
R.bits_for_100_errors=ceil(100./R.bpsk_ber);
R.time_for_100_errors_s=R.bits_for_100_errors/R.bpsk_bit_rate;
R.rx_input_dbm=7-70+20*log10(0.5);
R.noise_dbm=-174+6+10*log10(135e3);
R.snr_db=R.rx_input_dbm-R.noise_dbm;
r=10^(-3/20);
R.ask_fixed_threshold_pre_loss_10db=0.5*(Q(sqrt(10))+Q((2*r-1)*sqrt(10)));
R.ask_fixed_threshold_post_loss_10db=0.5*(Q(sqrt(10)/r)+Q((2*r-1)*sqrt(10)/r));
R.ask_optimal_after_drop_ber=Q(r*sqrt(10));
R.ask_fixed_half_power_ber=0.5*(Q(sqrt(10))+Q((sqrt(2)-1)*sqrt(10)));
b=[1 0 1 1 0 0 1]; d=zeros(1,numel(b)+1);
for k=1:numel(b), d(k+1)=xor(d(k),b(k)); end
R.input_bits=b; R.differential_with_reference=d;
inv=1-d; R.decoded_inverted=double(xor(inv(2:end),inv(1:end-1)));
oneError=d; oneError(5)=1-oneError(5);
R.decoded_with_d4_error=double(xor(oneError(2:end),oneError(1:end-1)));
fid=fopen(fullfile(dataDir,'calculations.json'),'w');
fprintf(fid,'%s\n',jsonencode(R,'PrettyPrint',true)); fclose(fid);
T=table(R.ebn0_db',R.noise_amplitude',R.bpsk_ber', ...
    R.bits_for_100_errors',R.time_for_100_errors_s', ...
    'VariableNames',{'EbN0_dB','NoiseAmplitude','BPSK_BER','BitsFor100Errors','Time_s'});
writetable(T,fullfile(dataDir,'design_table.csv'));

ebdb=0:0.05:14; g=10.^(ebdb/10);
f=figure('Units','centimeters','Position',[3 3 16.8 10.2],'Color','w');
semilogy(ebdb,Q(sqrt(2*g)),'-','LineWidth',1.6); hold on;
semilogy(ebdb,Q(sqrt(g)),'--','LineWidth',1.6);
semilogy(ebdb,0.5*exp(-g/2),'-.','LineWidth',1.6);
grid on; xlim([0 14]); ylim([1e-13 0.5]);
xlabel('E_b/N_0 (dB)'); ylabel('Bit error probability');
legend('BPSK','Coherent OOK','Envelope OOK (handout approximation)', ...
    'Location','southwest','FontSize',8);
set(gca,'FontName','Times New Roman','FontSize',10);
exportgraphics(f,fullfile(figDir,'ber_theory.pdf'),'ContentType','vector');
exportgraphics(f,fullfile(figDir,'ber_theory.png'),'Resolution',180); close(f);

f=figure('Units','centimeters','Position',[3 3 18 11.6],'Color','w');
tiledlayout(2,3,'TileSpacing','compact','Padding','compact');
names={'bpsk','qpsk'}; stages={'direct','mod_raw','mod_sampled'};
labels={'Chunks to Symbols','Modulator output','Matched filter + sampling'};
for row=1:2
    for col=1:3
        X=readmatrix(fullfile(dataDir,[names{row} '_' stages{col} '.csv']));
        nexttile; plot(X(:,1),X(:,2),'.','MarkerSize',2.5,'Color',[0.05 0.28 0.65]);
        axis equal; xlim([-1.65 1.65]); ylim([-1.65 1.65]); grid on;
        xlabel('In-phase'); ylabel('Quadrature');
        title([upper(names{row}) ': ' labels{col}],'FontWeight','normal','FontSize',8);
        set(gca,'FontName','Times New Roman','FontSize',8);
    end
end
exportgraphics(f,fullfile(figDir,'constellations.pdf'),'ContentType','vector');
exportgraphics(f,fullfile(figDir,'constellations.png'),'Resolution',200); close(f);
assert(isequal(R.decoded_inverted,b));
assert(abs(R.snr_db-47.6760624)<1e-6);
disp(T); disp(R);
