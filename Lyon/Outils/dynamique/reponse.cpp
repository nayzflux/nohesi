#include "Dynamique.h"
#include <iostream>
#include <cmath>
#include <algorithm>
using Lyon::FConduite;
static int mesurer(int type,double vitesse,bool manette)
{
    FConduite v;
    v.Vitesse=vitesse;
    v.Rapport=vitesse>18?4:vitesse>6?2:1;
    const double pas=1./240.;
    const double limite=type<3?1.:0.;
    const int tick=type==1||type==2?180:0;
    for(int i=0;i<tick;i++)v.Avancer(pas,0,0,1.,false,0,0,manette);
    const double debut=v.Angle;
    v.Vitesse=vitesse;
    int indice=-1;
    for(int i=1;i<=240;i++)
    {
        v.Avancer(pas,type==3?1.:0.,type==4?1.:0.,type==1?0.:type==2?-1.:limite,false,0,0,manette);
        if( (type==0 && v.Angle>=.5*(32./(1.+std::pow(vitesse/7.7,2)))*3.14159265359/180.)
          ||(type==1 && v.Angle<=.1*debut)
          ||(type==2 && v.Angle<=-.5*debut)
          ||(type==3 && v.Vitesse>=vitesse+.1)
          ||(type==4 && v.Vitesse<=vitesse-.1) )
        {indice=i;break;}
    }
    return indice<0?-1:int(std::round(indice*1000./240.));
}
int main()
{
    std::cout<<"input,kmh,braquage50_ms,rappel90_ms,inversion50_ms,gaz_0.1mps_ms,frein_0.1mps_ms\n";
    for(bool manette:{false,true})for(double vitesse:{0.,30.,70.})
    {
        std::cout<<(manette?"analogique":"clavier")<<","<<vitesse;
        for(int i=0;i<5;i++)
        {
            if(vitesse==0. && i==4){std::cout<<",na";continue;}
            std::cout<<","<<mesurer(i,vitesse/3.6,manette);
        }
        std::cout<<"\n";
    }
}
