#include "CarModel.h"

#include "GameFramework/Actor.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "ProceduralMeshComponent.h"
#include "Surface.h"

namespace DouaCar
{
enum EFinish
{
    Paint, Carbon, Rubber, Steel, Glass, White, Red, Running, Black, Daylight, Enamel, TintedChrome, Count
};

struct FSection
{
    TArray<FVector> Positions;
    TArray<FVector> Normals;
    TArray<int32> Indices;

    // Unreal's front face is clockwise. Compute the normal in the caller's
    // mathematical order, then reverse winding when writing the index buffer.
    void Triangle(int32 A, int32 B, int32 C)
    {
        const FVector N = FVector::CrossProduct(Positions[B] - Positions[A], Positions[C] - Positions[A]);
        if (N.IsNearlyZero())
        {
            return;
        }
        Normals[A] += N;
        Normals[B] += N;
        Normals[C] += N;
        Indices.Append({A, C, B});
    }
};

// One mesh section per finish, shared by every part with the same motion.
struct FParts
{
    FSection Sections[Count];

    template<class Sample>
    void Grid(EFinish Finish, int32 U, int32 V, Sample Point, bool bFlip = false)
    {
        FSection& S = Sections[Finish];
        for (int32 J = 0; J <= V; J++)
        {
            for (int32 I = 0; I <= U; I++)
            {
                const int32 D = S.Positions.Add(Point(double(I) / U, double(J) / V));
                S.Normals.Add(FVector::ZeroVector);
                if (I && J)
                {
                    const int32 A = D - U - 2;
                    const int32 B = bFlip ? D - 1 : A + 1;
                    const int32 C = bFlip ? A + 1 : D - 1;
                    S.Triangle(A, B, D);
                    S.Triangle(A, D, C);
                }
            }
        }
    }

    void Box(EFinish Finish, FVector Centre, FVector Size, FRotator Rotation = FRotator::ZeroRotator, double Radius = 0)
    {
        const FVector Half = Size * 0.5;
        Radius = FMath::Min(Radius, Half.GetMin());
        const FVector Core = Half - FVector(Radius);
        const FQuat Q = Rotation.Quaternion();
        const int32 Cuts = Radius > 0 ? 5 : 1;
        for (int Axis = 0; Axis < 3; Axis++)
        {
            for (double Sign : {-1., 1.})
            {
                Grid(Finish, Cuts, Cuts, [&](double U, double V)
                {
                    FVector P;
                    P[Axis] = Sign * Half[Axis];
                    const int B = (Axis + 1) % 3;
                    const int C = (Axis + 2) % 3;
                    auto Coordinate = [Radius](double T, double Extent)
                    {
                        const double Edge = T < 0.5 ? -1 : 1;
                        return Edge * (Extent - Radius + Radius * FMath::Min(1., FMath::Abs(T - 0.5) * 2.5 - 0.25));
                    };
                    P[B] = Coordinate(U, Half[B]);
                    P[C] = Coordinate(V, Half[C]);
                    const FVector Nearest = P.BoundToBox(-Core, Core);
                    return Centre + Q.RotateVector(Nearest + (P - Nearest).GetSafeNormal() * Radius);
                }, Sign < 0);
            }
        }
    }

    void Beam(EFinish Finish, FVector A, FVector B, double Width, double Height)
    {
        Box(Finish, (A + B) * 0.5, {(B - A).Size(), Width, Height}, (B - A).Rotation());
    }

    // Lathe a profile of (radius, axial depth) points around a local X axis.
    void Turn(EFinish Finish, FVector Hub, FRotator Orientation, std::initializer_list<FVector2D> Profile,
              int Facets = 48, double Aspect = 1)
    {
        const FQuat Q = Orientation.Quaternion();
        Grid(Finish, Facets, int(Profile.size()) - 1, [&](double U, double V)
        {
            const FVector2D P = Profile.begin()[FMath::RoundToInt(V * (Profile.size() - 1))];
            const double A = 2 * UE_DOUBLE_PI * U;
            return Hub + Q.RotateVector({P.Y, P.X * FMath::Cos(A), P.X * Aspect * FMath::Sin(A)});
        });
    }

    UProceduralMeshComponent* Attach(AActor* Owner, USceneComponent* Parent, UMaterialInstanceDynamic** Materials)
    {
        auto* Mesh = NewObject<UProceduralMeshComponent>(Owner);
        Mesh->SetupAttachment(Parent);
        Mesh->SetMobility(EComponentMobility::Movable);
        Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Mesh->SetCanEverAffectNavigation(false);
        for (int Index = 0; Index < Count; Index++)
        {
            FSection& S = Sections[Index];
            if (S.Indices.IsEmpty())
            {
                continue;
            }
            for (FVector& N : S.Normals)
            {
                N.Normalize();
            }
            Mesh->CreateMeshSection_LinearColor(Index, S.Positions, S.Indices, S.Normals, {}, {}, {}, false);
            Mesh->SetMaterial(Index, Materials[Index]);
        }
        Mesh->RegisterComponent();
        return Mesh;
    }
};

// Resampled from the coupe profiles in src/cars.js. Smooth the longitudinal
// curves while retaining exact seams for the windows and wheel openings.
struct FStation
{
    double X, Width, Shoulder, Belt, Crown, Rail;
};

constexpr FStation Stations[] =
{
    {-231, 66, 66, 83, 87, 47},
    {-227, 78, 70, 84, 87, 49},
    {-220, 87, 74, 85, 88, 52},
    {-208, 94, 77, 87, 88, 54},
    {-185, 101, 81, 91, 91, 56},
    {-155, 103, 82, 94, 97, 57},
    {-117, 103, 82, 94, 111, 59},
    {-82, 100, 79, 87, 123, 61},
    {-45, 93, 75, 83, 131, 61},
    {-22, 91, 74, 82, 132, 61},
    {10, 90, 73, 81, 130, 61},
    {29, 91, 73, 81, 125, 61},
    {57, 91, 74, 82, 110, 67},
    {96, 94, 76, 84, 82, 72},
    {123, 98, 73, 87, 76, 66},
    {155, 99, 70, 85, 70, 64},
    {194, 96, 58, 76, 62, 64},
    {209, 92, 50, 63, 58, 64},
    {221, 84, 45, 55, 56, 55},
    {229, 71, 41, 50, 52, 48},
    {232, 59, 39, 48, 51, 46}
};

constexpr double Axles[] = {139, -134};

struct FRib
{
    FVector P[11];

    FRib(double X, double Side)
    {
        int I = 0;
        const int Last = UE_ARRAY_COUNT(Stations) - 1;
        while (I < Last - 1 && Stations[I + 1].X < X)
        {
            I++;
        }
        const FStation& A = Stations[FMath::Max(I - 1, 0)];
        const FStation& B = Stations[I];
        const FStation& C = Stations[I + 1];
        const FStation& D = Stations[FMath::Min(I + 2, Last)];
        const double Span = C.X - B.X;
        auto At = [&](double FStation::* Key)
        {
            const double Left = (C.*Key - A.*Key) * Span / (C.X - A.X);
            const double Right = (D.*Key - B.*Key) * Span / (D.X - B.X);
            return FMath::CubicInterp(B.*Key, Left, C.*Key, Right, (X - B.X) / Span);
        };

        const double W = At(&FStation::Width);
        const double H = At(&FStation::Belt);
        const double Shoulder = At(&FStation::Shoulder);
        const double Top = At(&FStation::Crown);
        const double Rail = At(&FStation::Rail);
        const double Rise = Top - H;
        const double Distance = FMath::Min(FMath::Abs(X - Axles[0]), FMath::Abs(X - Axles[1]));
        const double Arch = Distance <= 40 ? 35 + FMath::Sqrt(1600 - Distance * Distance) : 14;
        const double Lip = Distance <= 43 ? 35 + FMath::Sqrt(1849 - Distance * Distance) : 20;

        P[0] = {X, Side * 52, Arch};
        P[1] = {X, Side * (W - 3), Arch};
        P[2] = {X, Side * (W - 0.6), Lip};
        P[3] = {X, Side * W, FMath::Max(Lip + 1, 16 + (Shoulder - 16) * 0.56)};
        P[4] = {X, Side * (W - 0.5), FMath::Max(Lip + 2, Shoulder)};
        P[5] = {X, Side * (W - 2), FMath::Max(Lip + 3, Shoulder * 0.6 + H * 0.4)};
        P[6] = {X, Side * (W - 6), H};
        P[7] = {X, Side * (Rail + 4), H + Rise * 0.84};
        P[8] = {X, Side * (Rail - 2), H + Rise * 0.95};
        P[9] = {X, Side * Rail * 0.55, Top};
        P[10] = {X, 0, Top + 1.2};
    }
};

void Coachwork(FParts& Shell, FParts& Windows)
{
    for (double Side : {-1., 1.})
    {
        TArray<FRib> Ribs;
        for (int X = -231; X <= 232; X++)
        {
            Ribs.Emplace(X, Side);
        }
        for (int Row = 0; Row < 10; Row++)
        {
            auto Panel = [Row](int X)
            {
                if (Row < 2 || (Row < 6 && (X == -52 || X == 80)))
                {
                    return Carbon;
                }
                if (Row == 6 && X >= -113 && X < 79)
                {
                    return X >= -54 && X < -48 ? Carbon : Glass;
                }
                if (Row >= 8 && ((X >= 25 && X < 94) || (X >= -157 && X < -67)))
                {
                    return Glass;
                }
                return Paint;
            };
            for (int Start = -231; Start < 232;)
            {
                const EFinish Finish = Panel(Start);
                int End = Start + 1;
                while (End < 232 && Panel(End) == Finish)
                {
                    End++;
                }
                FParts& Parts = Finish == Glass ? Windows : Shell;
                Parts.Grid(Finish, End - Start, 3, [&](double U, double V)
                {
                    const FRib& Rib = Ribs[231 + Start + FMath::RoundToInt(U * (End - Start))];
                    const FVector* P = Rib.P;
                    const FVector M = (P[Row + 1] - P[FMath::Max(0, Row - 1)]) * 0.45;
                    const FVector N = (P[FMath::Min(10, Row + 2)] - P[Row]) * 0.45;
                    return FMath::CubicInterp(P[Row], M, P[Row + 1], N, V);
                }, Side > 0);
                Start = End;
            }
        }
        for (const FRib* End : {&Ribs[0], &Ribs.Last()})
        {
            Shell.Grid(Paint, 1, 9, [&](double U, double V)
            {
                FVector P = End->P[1 + FMath::RoundToInt(9 * V)];
                P.Y *= U;
                return P;
            }, Side * End->P[0].X < 0);
        }
    }
    Shell.Box(Rubber, {0, 0, 40}, {392, 106, 43}, {}, 10);
    Shell.Box(Carbon, {0, 0, 13}, {413, 125, 3}, {}, 1);
    for (double Side : {-1., 1.})
    {
        Shell.Box(Carbon, {0, 49 * Side, 11}, {259, 6, 4}, {}, 1);
    }
}

void Wheel(FParts& Rim, double Side)
{
    const FRotator Out(0, 90 * Side, 0);
    Rim.Turn(Rubber, {}, Out, {
        {1,-14}, {29,-14}, {34,-12}, {35,-10}, {35,-7}, {34,-6.7}, {34,-6},
        {35,-5.7}, {35,-1}, {34,-0.7}, {34,0}, {35,0.3}, {35,6}, {34,6.3},
        {34,7}, {35,7.3}, {35,10}, {34,13}, {32,15}, {29,15.8}, {26,15}, {26,8}
    }, 72);
    Rim.Turn(Steel, {}, Out, {{27,13},{27,15},{26,15.5},{25,15},{24,9},{22,8}});
    Rim.Turn(Carbon, {}, Out, {{25,8},{25,12},{24,12.5},{22,10},{20,8},{0,8}});
    Rim.Turn(Steel, {}, Out, {{21,9},{21,10},{9,10},{7,11},{4,11}});
    Rim.Turn(Carbon, {}, Out, {{8,10},{6,15},{4,16},{0,16}});
    Rim.Turn(Steel, {}, Out, {{4,15},{4,17},{3,17},{3,16}}, 12);
    Rim.Turn(Paint, {}, Out, {{2.5,16},{2.5,16.5},{0,16.5}}, 12);

    for (int I = 0; I < 10; I++)
    {
        const double Angle = I * UE_DOUBLE_PI / 5;
        auto Radial = [Side, Angle](double Radius, double Offset, double Depth)
        {
            return FVector(Radius * FMath::Cos(Angle + Offset), Side * Depth, Radius * FMath::Sin(Angle + Offset));
        };
        for (double S : {-1., 1.})
        {
            Rim.Beam(Carbon, Radial(5, 0, 14), Radial(25, S * 0.12, 14), 2.4, 1.5);
            for (double R : {15., 19.})
            {
                Rim.Turn(Black, Radial(R, 0.31 + S * 0.08, 10.1), Out, {{0.65,0},{0,0}}, 6);
            }
        }
    }
}

void Front(FParts& Shell)
{
    Shell.Box(Carbon, {208, 0, 12}, {56, 179, 6}, {}, 3);
    Shell.Box(White, {236.5, 0, 31}, {1, 52, 11}, {}, 0.5);
    Shell.Box(Black, {232, 0, 30}, {5, 113, 31}, {}, 2);
    for (int I = 0; I < 5; I++)
    {
        Shell.Box(Carbon, {235, 0, 20. + 5 * I}, {2, 108, 1.2});
    }
    for (double S : {-1., 1.})
    {
        const FRotator Corner(0, S * 30, 0);
        Shell.Box(Carbon, {222, S * 77, 12}, {24, 48, 7}, Corner, 3);
        Shell.Box(Black, {225, S * 75, 33}, {10, 42, 30}, Corner, 4);
        for (int I = 0; I < 3; I++)
        {
            Shell.Box(Carbon, {230, S * 78, 22. + I * 6}, {4, 39, 1.6}, Corner);
        }
        Shell.Box(Daylight, {231, S * 78, 42}, {2, 32, 2}, Corner, 1);

        const FVector Centre(216, S * 71, 66);
        const FRotator Aim(47, S * 9, 0);
        Shell.Turn(Carbon, Centre, Aim, {{17,-13},{18,-4},{17,0},{15,0}}, 48, 1.2);
        Shell.Turn(Glass, Centre, Aim, {{16,0},{13,1},{0,1.3}}, 48, 1.2);
        Shell.Turn(Steel, Centre, Aim, {{7,1},{6,2},{5,2}});
        Shell.Turn(Black, Centre, Aim, {{5,2},{0,2}});
        for (double Y : {-8., 8.})
        {
            for (double Z : {-9., 9.})
            {
                Shell.Box(Daylight, Centre + Aim.RotateVector({1.7, Y, Z}), {2, 6, 2}, Aim, 0.8);
            }
        }

        Shell.Box(Carbon, {153, S * 30, 72}, {55, 39, 4}, {-11, S * 5, 0}, 2);
        for (int I = 0; I < 5; I++)
        {
            const double X = 149. - 7 * I;
            Shell.Box(Black, {X, S * 30, 75.5 + 1.3 * I}, {3, 35, 3.5}, {-24, S * 5, 0});
            const FRib Rib(X, S);
            Shell.Box(Carbon, {X, S * 87, Rib.P[6].Z}, {4, 15, 2.5}, {}, 1);
        }
    }
}

void Flanks(FParts& Shell)
{
    for (double S : {-1., 1.})
    {
        Shell.Beam(Carbon, {56, S * 83, 84}, {54, S * 105, 91}, 7, 4);
        Shell.Box(Carbon, {55, S * 105, 92}, {21, 24, 14}, {}, 6.9);
        Shell.Box(Steel, {44.7, S * 105, 92}, {1, 16, 8}, {}, 0.5);
        Shell.Box(Carbon, {-42, S * 93, 71}, {15, 3, 4}, {0, -S * 8, 0}, 1.5);
        Shell.Box(Carbon, {2, S * 90, 14}, {180, 11, 9}, {}, 3);
        Shell.Box(Carbon, {-78, S * 98, 48}, {22, 8, 31}, {17, S * -7, 0}, 3);
        Shell.Box(Carbon, {89, S * 96, 33}, {13, 4, 42}, {9, 0, 0}, 1.5);
    }
}

// An inverted foil with a rounded leading edge and a fine trailing edge.
// The end plates close the two outer ends of each loft.
void Wing(FParts& Shell, FVector Centre, double Chord, double Incidence)
{
    const FQuat Tilt = FRotator(Incidence, 0, 0).Quaternion();
    Shell.Grid(Carbon, 48, 12, [&](double U, double V)
    {
        const double Angle = 2 * UE_DOUBLE_PI * U;
        const double T = 0.5 * (1 - FMath::Cos(Angle));
        const double Thickness = 0.087 * FMath::Sin(Angle) * (1.0 - 0.65 * T);
        const double Camber = -0.15 * T * (1 - T);
        const double Span = V * 2 - 1;
        const double Sweep = -Span * Span;
        return Centre + Tilt.RotateVector({
            (0.5 - T) * Chord + Sweep,
            Span * 100.5,
            (Thickness + Camber) * Chord
        });
    }, true);
}

// Wrap the bumper around the tub. The cut-out follows the number plate,
// while the flanks step back into the side radiators below the light bar.
void Bumper(FParts& Shell, double Side)
{
    auto Profile = [Side](double Y, double Z)
    {
        const double Bend = FMath::Max(0., Y - 53.);
        const double Rolloff = 0.015 * Bend * Bend;
        const double Edge = FMath::Min(1., FMath::Max(0., (Y - 30.) / 10.));
        const double Waist = FMath::Clamp((Z - 48.) / 8., 0., 1.);
        const double Rim = FMath::Clamp((36. - Z) / 5., 0., 1.);
        const double Relief = FMath::Max(Edge, FMath::Max(Waist, Rim));
        const double Bulge = 1. - FMath::Square((Z - 45.) / 23.);
        const double X = -231.6 - Relief * (1.1 + 4.3 * Bulge) + Rolloff;
        return FVector(X, Side * Y, Z);
    };
    Shell.Grid(Paint, 50, 23, [&](double U, double V)
    {
        return Profile(90 * U, 24 + 44 * V);
    }, Side > 0);
    Shell.Grid(Carbon, 50, 6, [&](double U, double V)
    {
        const double Y = 90 * U;
        const double Arch = 1. - FMath::Clamp((Y - 18.) / 10., 0., 1.);
        const FVector P = Profile(Y, 28 + Arch * 5);
        return P + FVector(-1.5 - FMath::Sin(UE_DOUBLE_PI * V) * 2, 0, -V * (13 + Arch * 5));
    }, Side < 0);
    for (double Y : {42., 59.})
    {
        const FVector Sensor = Profile(Y, 44);
        Shell.Turn(TintedChrome, Sensor, {0, 180, 0}, {{1.1,0},{1.1,0.3},{0.85,0.3}});
        Shell.Turn(Paint, Sensor, {0, 180, 0}, {{0.85,0.25},{0,0.25}});
    }
    const FVector Inset = Profile(42, 30);
    Shell.Box(Black, Inset, {2.2, 33, 3.8}, {}, 1);
    Shell.Box(Red, Inset - FVector(1.2, 0, 0), {1.2, 30, 2.2}, {}, 0.6);
}

void Rear(FParts& Shell)
{
    Shell.Box(Carbon, {-211, 0, 21}, {49, 164, 16}, {7, 0, 0}, 7);
    Shell.Box(Black, {-237, 0, 22}, {6, 45, 21}, {}, 3);
    Shell.Box(Carbon, {-232, 0, 43}, {4, 62, 16}, {}, 1.5);
    Shell.Box(White, {-234.5, 0, 43}, {1, 52, 11}, {}, 0.5);
    Shell.Box(Black, {-183, 0, 91}, {46, 111, 4}, {10, 0, 0}, 2);
    Shell.Box(Carbon, {-183, 0, 95}, {45, 8, 4}, {10, 0, 0}, 1.5);
    for (int I = 0; I < 8; I++)
    {
        Shell.Box(TintedChrome, {-163. - 5.5 * I, 0, 97. - 0.95 * I}, {0.8, 105, 0.9});
    }

    for (double S : {-1., 1.})
    {
        Bumper(Shell, S);
        // Trace the deck-lid seam over the curved outer shoulder.
        Shell.Grid(Rubber, 70, 1, [&](double U, double V)
        {
            const FRib Rib(-226 + U * 69, S);
            return Rib.P[7] + FVector(0, S * V * 0.6, 0.32);
        }, S < 0);
        Shell.Box(Enamel, {-235.1, S * 23.8, 43}, {0.4, 4.2, 10.6});
        Shell.Box(White, {-235.4, S * 23.8, 40}, {0.3, 1.2, 2});
        Shell.Turn(Steel, {-235.4, S * 16, 47.2}, {0, 180, 0}, {{0.4,0},{0,0}}, 10);
        Shell.Box(Running, {-183, S * 1.5, 97.3}, {41, 1.4, 1.5}, {10, 0, 0}, 0.6);
        const FRotator Corner(0, -S * 35, 0);
        Shell.Box(Black, {-224, S * 80, 41}, {13, 30, 32}, Corner, 5);
        for (int I = 0; I < 4; I++)
        {
            Shell.Box(Carbon, {-230, S * 84, 31. + I * 6}, {4, 25, 1.6}, Corner);
        }
        Shell.Box(Red, {-230, S * 84, 54}, {3, 25, 2}, Corner, 1);
        Shell.Box(Carbon, {-192, S * 97, 33}, {24, 4, 43}, {-14, 0, 0}, 1.8);
        for (double Y : {34., 54., 72.})
        {
            Shell.Box(Carbon, {-222, S * Y, 17}, {44, 2, 16}, {-7, 0, 0});
        }

        const FVector Pipe(-242, S * 11, 22);
        Shell.Turn(TintedChrome, Pipe, {0, 180, 0}, {{9,-10},{9,0},{8.5,1.3},{7.8,1},{7.8,-2}});
        Shell.Turn(Steel, Pipe, {0, 180, 0}, {{8.5,1.3},{8.25,1.4},{8,1.2}});
        Shell.Turn(Black, Pipe, {0, 180, 0}, {{7.8,-1},{0,-1}});
        Shell.Turn(TintedChrome, Pipe, {0, 180, 0}, {{6.5,-1},{6.5,-0.6},{6.1,-0.6},{6.1,-1}});
        for (int I = 0; I < 7; I++)
        {
            Shell.Box(Carbon, {-184, S * (6 + I * 7), 94}, {46, 3, 5}, {10, 0, 0}, 1);
        }

        // Swan-neck supports suspend both aerofoils from above.
        Shell.Beam(Carbon, {-184, S * 49, 92}, {-169, S * 49, 143}, 5, 9);
        Shell.Beam(Carbon, {-165, S * 49, 142}, {-204, S * 49, 149}, 5, 6);
        Shell.Box(Carbon, {-201, S * 49, 142}, {7, 5, 13});
        Shell.Box(Carbon, {-206, S * 101, 140}, {55, 4, 23}, {-12, 0, 0}, 2);
        Shell.Box(Carbon, {-207, S * 97, 138}, {30, 7, 5}, {-10, 0, 0}, 2);
        Shell.Box(TintedChrome, {-207, S * 97, 140}, {30, 4, 1}, {-10, 0, 0}, 0.4);
        Shell.Box(Paint, {-204, S * 101, 151}, {51, 4.2, 1.3}, {-12, 0, 0});
        for (double X : {-188., -214.})
        {
            Shell.Turn(Steel, {X, S * 103.2, 140}, {0, S * 90, 0}, {{1.3,0},{0,0}}, 10);
        }

        const FVector Contour[] = {
            {-232,0,76}, {-232,60,76}, {-231,70,77}, {-228,78,77},
            {-221,86,77}, {-209,93,76}
        };
        auto Lens = [&](EFinish Finish, double Depth, double Height, double Offset)
        {
            Shell.Grid(Finish, 5, 1, [&](double U, double V)
            {
                FVector P = Contour[FMath::RoundToInt(5 * U)];
                P.X -= Depth;
                P.Y *= S;
                P.Z += Offset + (V - 0.5) * Height * (U == 1 ? 0.42 : 1);
                return P;
            }, S > 0);
        };
        Lens(Black, 1, 14, -2.0);
        Lens(TintedChrome, 1.1, 0.5, -8.7);
        Lens(Red, 1.2, 6.7, 1.7);
        Lens(Running, 1.6, 1.5, 2.8);
        Lens(TintedChrome, 1.7, 0.45, 4.4);
        Lens(Black, 1.6, 0.55, -0.5);
        for (int I = 0; I < 8; I++)
        {
            Shell.Box(Running, {-234, S * (41 + 2.5 * I), 76}, {0.8, 1.4, 1.8});
        }
    }
    Wing(Shell, {-202, 0, 137}, 37, -10);
    Wing(Shell, {-224, 0, 147}, 19, -22);
    Shell.Box(Carbon, {-232, 0, 150}, {2.2, 201, 6.7}, {-5, 0, 0}, 0.9);
    Shell.Box(TintedChrome, {-233, 0, 153}, {1, 200, 0.45});
}

// Raised, bevel-free lettering at actual plate scale. Coordinates are
// measured on the rear face, with rows running from top to bottom.
void Inscription(FParts& Shell, EFinish Finish, const char* Text, FVector Centre, double Height, double Spacing = 0.87)
{
    const int32 Length = FCStringAnsi::Strlen(Text);
    const double Direction = Centre.X > 0 ? 1 : -1;
    for (int I = 0; I < Length; I++)
    {
        const char* Path = "";
        switch (Text[I])
        {
        case 'P': Path = "08007081837404"; break;
        case 'O': Path = "100108788781700010"; break;
        case 'R': Path = "08007081837404 4488"; break;
        case 'S': Path = "80100103147477781808"; break;
        case 'C': Path = "801001071888"; break;
        case 'H': Path = "0008 8088 0484"; break;
        case 'E': Path = "80000888 0464"; break;
        case 'G': Path = "8010010718788444"; break;
        case 'T': Path = "0080 4048"; break;
        case '3': Path = "007081837444 447485877808"; break;
        case 'L': Path = "000888"; break;
        case 'Y': Path = "004480 4448"; break;
        case '9': Path = "08788781701001031484"; break;
        case '2': Path = "01107081830888"; break;
        case '-': Path = "2464"; break;
        }
        const double Step = Height / 8;
        const double Left = (0.5 * (Length - 1) - I) * Height * Spacing;
        FVector Previous = FVector::ZeroVector;
        bool bNewStroke = true;
        while (*Path)
        {
            if (*Path == ' ')
            {
                bNewStroke = true;
                Path++;
                continue;
            }
            const double Y = Left - (Path[0] - '4') * Step * 0.65;
            const double Z = (4 - (Path[1] - '0')) * Step;
            const FVector Next = Centre + FVector(0, Direction * Y, Z);
            if (!bNewStroke)
            {
                Shell.Beam(Finish, Previous, Next, Step, Step);
            }
            Previous = Next;
            Path += 2;
            bNewStroke = false;
        }
    }
}

void Cockpit(FParts& Shell, FParts& Steering)
{
    // Black headliner and weather seals sit just inside the body skin,
    // leaving the yellow A-pillars visible only from outside the car.
    for (double Side : {-1., 1.})
    {
        Shell.Grid(Rubber, 72, 8, [&](double U, double V)
        {
            const FRib Rib(24 + U * 70, Side);
            const FVector Outer = FMath::Lerp(Rib.P[6], Rib.P[7], FMath::Clamp(1 - (U - 0.78) * 5, 0., 1.));
            return FMath::Lerp(Outer, Rib.P[8], V) - FVector(0, 1.6 * Side, 1.5);
        }, Side < 0);
        Shell.Grid(Rubber, 40, 8, [&](double U, double V)
        {
            const FRib Rib(-54 + U * 79, Side);
            return FMath::Lerp(Rib.P[7], Rib.P[10], V) - FVector(0, 0, 1.7);
        }, Side < 0);
        Shell.Grid(Black, 72, 1, [&](double U, double V)
        {
            const FRib Rib(24 + U * 70, Side);
            return Rib.P[8] - FVector(0, Side * 1.7 * V, 1.2);
        }, Side < 0);
        Shell.Box(Rubber, {20, 81 * Side, 79}, {108, 8, 6}, {}, 2);
    }
    Shell.Box(Rubber, {69, 0, 76}, {44, 162, 15}, {}, 7);
    Shell.Box(Black, {86, 0, 83}, {8, 137, 4}, {}, 2);
    Shell.Beam(Carbon, {87, -57, 86}, {89, 11, 86}, 1.6, 1.8);
    Shell.Beam(Carbon, {88, -11, 86.4}, {85, 58, 86.4}, 1.6, 1.8);
    Shell.Box(Carbon, {75, 0, 84}, {5, 95, 1}, {}, 0.5);
    for (int I = -20; I <= 20; I++)
    {
        Shell.Box(Black, {75, 2.2 * I, 84.5}, {4, 1.4, 0.25});
    }
    Shell.Box(Carbon, {46, 0, 73}, {10, 161, 17}, {}, 4);
    Shell.Box(Steel, {41, 12, 72}, {1, 120, 0.7});
    Shell.Box(Rubber, {55, -37, 79}, {25, 55, 16}, {}, 8);
    Shell.Box(Black, {42, -37, 80}, {4, 50, 16}, {}, 2);
    Shell.Grid(Rubber, 42, 16, [&](double U, double V)
    {
        const double Arch = FMath::Sin(U * UE_DOUBLE_PI);
        return FVector(37 + V * 34, -64 + U * 54, 80 + Arch * (11 - V * V * 8));
    });
    Shell.Beam(TintedChrome, {40, -59, 88}, {40, -15, 88}, 1.2, 0.4);
    Shell.Box(Black, {40, 4, 76}, {2, 27, 11}, {}, 0.9);
    for (int I = 0; I < 5; I++)
    {
        Shell.Box(Carbon, {38.6, 4, 72. + I * 2}, {0.8, 26, 0.5});
    }
    Shell.Box(TintedChrome, {38, 4, 76}, {1.6, 4, 1}, {}, 0.4);
    Shell.Box(Carbon, {38, -37, 73}, {15, 11, 12}, {}, 2);
    for (int I = -1; I <= 1; I++)
    {
        const FVector Gauge(39, -37. + 13 * I, 81);
        const FRotator Facing(0, 180, 0);
        const double Radius = I == 0 ? 7 : 5;
        Shell.Turn(Steel, Gauge, Facing, {{Radius,-2},{Radius,0},{Radius - 0.4,0}});
        Shell.Turn(Black, Gauge, Facing, {{Radius - 0.4,-0.1},{0,-0.1}});
        Shell.Turn(TintedChrome, Gauge, Facing, {{0.7,0},{0.6,0.28},{0,0.28}});
        for (int Tick = 0; Tick <= 40; Tick++)
        {
            const double A = (Tick - 20) * 0.115;
            const FVector Ray(0, FMath::Sin(A), FMath::Cos(A));
            const bool bMajor = Tick % 4 == 0;
            const double Width = bMajor ? 0.18 : 0.08;
            const EFinish Mark = Tick > 34 ? Red : White;
            const FVector Tip = Gauge + Ray * (Radius - 0.6);
            Shell.Beam(Mark, Tip, Tip - Ray * (bMajor ? 0.8 : 0.35), Width, Width);
        }
        Shell.Beam(Red, Gauge, Gauge + FVector(-0.2, -Radius * 0.55, Radius * 0.48), 0.28, 0.28);
    }
    for (double S : {-1., 1.})
    {
        Shell.Box(Rubber, {0, 81 * S, 68}, {133, 9, 21}, {}, 4);
        Shell.Box(Carbon, {-37, 37 * S, 79}, {13, 51, 56}, {12, 0, 0}, 6);
        Shell.Box(Rubber, {-41, 37 * S, 109}, {13, 33, 24}, {12, 0, 0}, 6);
        Shell.Beam(Paint, {-68, 61 * S, 114}, {-115, -54 * S, 65}, 4, 4);
    }

    Steering.Turn(Rubber, {}, {}, {
        {15,-2}, {17,-1.7}, {18,0}, {17,1.8}, {15,2}, {14,1}, {14,-1}, {15,-2}
    }, 64);
    Steering.Box(Paint, {0, 0, 16}, {4.3, 1.5, 4.3}, {}, 0.7);
    for (int I = 0; I < 128; I++)
    {
        const double A = I * UE_DOUBLE_PI / 64;
        const FVector Inner(-1.65, 14.75 * FMath::Cos(A), 14.75 * FMath::Sin(A));
        Steering.Box(TintedChrome, Inner, {0.18, 0.48, 0.12}, {0, 0, -FMath::RadiansToDegrees(A) - 25});
    }
    Steering.Box(Carbon, {0, 0, -1}, {3, 31, 5}, {}, 1.4);
    Steering.Box(Carbon, {0, 0, -10}, {3, 4, 11}, {}, 1.4);
    Steering.Turn(Rubber, {}, {0, 180, 0}, {{6,-2},{6,2},{5,3},{0,3}});
    Steering.Box(Paint, {-3.2, 0, 0}, {0.5, 2.4, 3}, {}, 0.25);
    for (double Side : {-1., 1.})
    {
        Steering.Turn(Steel, {-2, Side * 10, 0}, {0, 180, 0}, {{2,-1},{2,0},{0,0}});
        Steering.Turn(Black, {-2, Side * 10, 0}, {0, 180, 0}, {{1.7,0},{1.7,0.2},{0,0.2}});
        Steering.Box(Steel, {3, Side * 11, 3}, {1, 3, 13}, {}, 0.5);
    }
}
} // namespace DouaCar

void FCarModel::Build(AActor* Owner, USceneComponent* Parent)
{
    using namespace DouaCar;
    UMaterialInstanceDynamic* Finishes[Count] = {};
    auto Finish = [&](EFinish Index, FColor Colour, float Roughness, float Metallic)
    {
        Finishes[Index] = DouaSurface(Owner, FLinearColor::FromSRGBColor(Colour), Roughness, Metallic);
    };
    Finish(Paint, FColor(235, 148, 0), 0.16f, 0.31f);
    Finish(Carbon, FColor(31, 33, 38), 0.24f, 0.48f);
    Finish(Rubber, FColor(27, 28, 32), 0.77f, 0.02f);
    Finish(Steel, FColor(193, 196, 201), 0.23f, 0.86f);
    Finish(Glass, FColor(30, 45, 54), 0.08f, 0.76f);
    Finish(Enamel, FColor(14, 43, 132), 0.32f, 0.08f);
    Finish(TintedChrome, FColor(79, 83, 91), 0.20f, 0.83f);
    Finish(White, FColor(248, 245, 236), 0.32f, 0.03f);
    Finish(Red, FColor(167, 8, 24), 0.18f, 0.17f);
    Finish(Running, FColor(245, 18, 25), 0.14f, 0.05f);
    Finish(Black, FColor(9, 10, 14), 0.60f, 0.04f);
    Finish(Daylight, FColor(248, 245, 236), 0.18f, 0.05f);
    Finishes[Daylight]->SetVectorParameterValue(TEXT("Glow"), FLinearColor(8200, 8150, 7800));
    Tail = Finishes[Running];
    bBrakeLights = true;

    FParts Shell;
    FParts Glazing;
    FParts Steering;
    Coachwork(Shell, Glazing);
    Front(Shell);
    Flanks(Shell);
    Rear(Shell);
    Cockpit(Shell, Steering);
    Inscription(Shell, Black, "LY-992-RS", {-235.5, 0, 43}, 6, 0.80);
    Inscription(Shell, Black, "GT3 RS", {-234.5, 0, 59}, 5.3);
    Inscription(Shell, Black, "LY-992-RS", {237.5, 0, 31}, 6);
    Inscription(Shell, Steel, "PORSCHE", {-234, 0, 70.7}, 4.4, 1.65);
    Inscription(Shell, White, "PORSCHE", {-233.8, 0, 150}, 4.4, 1.9);
    Shell.Attach(Owner, Parent, Finishes);
    Windows = Glazing.Attach(Owner, Parent, Finishes);
    SteeringWheel = Steering.Attach(Owner, Parent, Finishes);
    SteeringWheel->SetRelativeLocation({29, -37, 73});

    int Index = 0;
    for (double X : Axles)
    {
        for (double Side : {-1., 1.})
        {
            FParts Rim;
            Wheel(Rim, Side);
            auto* Component = Rim.Attach(Owner, Parent, Finishes);
            Component->SetRelativeLocation({X, Side * (X > 0 ? 83 : 87.5), 35});
            Wheels[Index++] = Component;
        }
    }
    Update(0, 0, false);
}

void FCarModel::Update(float SteeringRadians, float WheelRadians, bool Braking)
{
    if (!SteeringWheel)
    {
        return;
    }
    const double Yaw = FMath::RadiansToDegrees(SteeringRadians);
    const double Pitch = -FMath::RadiansToDegrees(WheelRadians);
    for (int I = 0; I < 4; I++)
    {
        Wheels[I]->SetRelativeRotation(FRotator(Pitch, I < 2 ? Yaw : 0, 0));
    }
    SteeringWheel->SetRelativeRotation(FRotator(-14, 0, Yaw * 8));
    if (Braking != bBrakeLights && Tail)
    {
        bBrakeLights = Braking;
        // Keep the stop lights legible against sunlight on the paint.
        const float Intensity = Braking ? 240000.f : 16000.f;
        Tail->SetVectorParameterValue(TEXT("Glow"), FLinearColor(1, 0.006f, 0.01f) * Intensity);
    }
}

void FCarModel::SetCockpit(bool bInside)
{
    if (Windows)
    {
        Windows->SetVisibility(!bInside);
    }
}
